"""Score output against labelled examples and summarise repeated runs."""
import argparse
import json
import re
import sys
import uuid
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROTECTED_RESULTS = {
    (ROOT / "evaluation" / "results").resolve(),
    (ROOT / "evaluation" / "rules_only").resolve(),
}
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from cli import execute, make_llm, resolve  # noqa: E402
from data import Files, InputError, read_jsonl  # noqa: E402
from llm import LLMError  # noqa: E402
from store import Store, jsonl, write_atomic  # noqa: E402


QUEUED = {"split", "merged", "meaning_changed"}


def label_fields(label):
    src = next(k for k in label if re.fullmatch(r"v\d+_claim_id", k))
    dst = next(k for k in label if re.fullmatch(r"v\d+_claim_ids", k))
    return label[src], label[dst], label["relation"]


def score(labels, rows, reviews):
    """Expected: reviewed `same` -> carry; split/merged/meaning_changed -> queue; otherwise no row."""
    by_target = {r["claim_id"]: r for r in rows}
    by_source = {}
    for r in rows:
        for s in r["source_claim_ids"]:
            by_source.setdefault(s, []).append(r)
    tally = Counter(dict.fromkeys(
        ["correct_carry", "wrong_carry", "lost", "queued_as_expected", "missed_queue",
         "correct_no_action", "unneeded_queue"], 0))
    details = []
    for label in labels:
        src, dsts, rel = label_fields(label)
        mine = by_source.get(src, [])
        carried = [r for r in mine if r["action"] == "carry"]
        reviewed = src in reviews
        if not reviewed or rel == "no_counterpart":
            expect = "none"
        elif rel == "same":
            expect = "carry"
        elif rel in QUEUED:
            expect = "queue"
        else:
            raise ValueError(f"unknown relation {rel!r}")

        good = [r for r in carried if expect == "carry" and r["claim_id"] in dsts
                and r["decision"] == reviews[src]["decision"]]
        if len(good) < len(carried):
            outcome = "wrong_carry"
        elif expect == "carry":
            outcome = "correct_carry" if good else "lost"
        elif expect == "queue":
            ok = all(by_target.get(d, {}).get("action") == "queue" for d in dsts)
            outcome = "queued_as_expected" if ok else "missed_queue"
        else:
            outcome = "unneeded_queue" if mine else "correct_no_action"
        tally[outcome] += 1
        details.append({"source": src, "targets": dsts, "relation": rel, "expected": expect, "outcome": outcome,
                        "got": [{"claim_id": r["claim_id"], "action": r["action"], "method": r["method"]} for r in mine]})
    carries = tally["correct_carry"] + tally["wrong_carry"]
    wanted = sum(d["expected"] == "carry" for d in details)
    return {**tally, "examples": len(details),
            "carry_precision": round(tally["correct_carry"] / carries, 4) if carries else None,
            "carry_recall": round(tally["correct_carry"] / wanted, 4) if wanted else None}, details


def per_1000(report):
    n = report["target_claims"] or 1
    u = report["llm"]
    scale = 1000 / n
    return {"seconds_per_1000": round(report["seconds"] * scale, 2),
            "model_calls_per_1000": round(u["calls"] * scale, 1),
            "tokens_per_1000": round((u["input_tokens"] + u["output_tokens"]) * scale),
            "usd_per_1000": None if u["cost_usd"] is None else round(u["cost_usd"] * scale, 4)}


def aggregate(runs):
    """Mean, min and max of each metric, plus how often runs agree on each target."""
    out = {}
    for k, v in runs[0]["metrics"].items():
        vals = [r["metrics"][k] for r in runs if r["metrics"][k] is not None]
        if vals:
            out[k] = {"mean": round(sum(vals) / len(vals), 4), "min": min(vals), "max": max(vals)}
    seen = {}
    for r in runs:
        for row in r["rows"]:
            seen.setdefault(row["claim_id"], []).append((row["action"], tuple(row["source_claim_ids"])))
    unstable = sorted(c for c, v in seen.items() if len(v) < len(runs) or len(set(v)) > 1)
    return {"runs": len(runs), "metrics": out, "unstable_targets": unstable,
            "agreement": round(1 - len(unstable) / len(seen), 4) if seen else 1.0}


def main(argv=None):
    p = argparse.ArgumentParser(description="Score review migration against labelled examples.")
    p.add_argument("--data", action="append", help="input folder; repeat to layer a later pack on top")
    p.add_argument("--live", action="store_true", help="score the hidden pack in data/live/v2/raw")
    p.add_argument("--from", dest="v_from", type=int)
    p.add_argument("--to", dest="v_to", type=int)
    p.add_argument("--no-llm", action="store_true", help="skip the model; reworded claims are queued")
    p.add_argument("--votes", type=int, default=3, help="model samples that must agree")
    p.add_argument("--temperature", type=float, default=0.6)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--alias", action="append", metavar="OLD=NEW", help="manual predicate rename")
    p.add_argument("--labels")
    p.add_argument("--repeats", type=int, default=5)
    p.add_argument("--results", default=str(ROOT / "evaluation" / "results"))
    p.add_argument("--skip-changelog-parser", action="store_true", help="make the model infer predicate renames")
    p.add_argument("--state", default=str(ROOT / ".cache"), help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    if args.votes < 1 or args.repeats < 1 or args.workers < 1:
        p.error("--votes, --repeats and --workers must be at least 1")
    if not args.v_from and not args.v_to:
        args.v_from, args.v_to = 1, 2
    if args.live and args.results == str(ROOT / "evaluation" / "results"):
        args.results = str(ROOT / "evaluation" / "live")
    if args.live and Path(args.results).resolve() in PROTECTED_RESULTS:
        print("error: live evaluation cannot write to evaluation/results or evaluation/rules_only", file=sys.stderr)
        return 2
    try:
        hop = resolve(args)
        files = Files(args.data)
        path = Path(args.labels) if args.labels else files.find("labelled_examples.jsonl")
        if not path or not path.is_file():
            raise InputError("labels file not found")
        labels = [r for _, r in read_jsonl(files, path, [])]
        if not labels or not any(re.fullmatch(rf"v{args.v_from}_claim_id", k) for k in labels[0]):
            raise InputError(f"{path} has no labels for v{args.v_from}")
        dest = Path(args.results)
        store = Store(dest)
        batch = uuid.uuid4().hex[:8]  # fresh cache per evaluation, so every repeat really calls the model
        runs = []
        for i in range(1 if args.no_llm else args.repeats):
            llm = make_llm(args, store, f"{batch}-{i}")
            pack, rows, _, report = execute(args, hop, llm, use_parser=not args.skip_changelog_parser)
            metrics, details = score(labels, rows, pack.reviews)
            metrics.update(carried=report["carried"], queue_size=report["queued"], dropped=report["dropped"],
                           **per_1000(report))
            runs.append({"metrics": metrics, "rows": rows})
            write_atomic(dest / f"run{i + 1}_output.jsonl", jsonl(rows))
            write_atomic(dest / f"run{i + 1}_examples.jsonl", jsonl(details))
            write_atomic(dest / f"run{i + 1}_report.json", json.dumps({**report, "metrics": metrics}, indent=2) + "\n")
            print(f"run {i + 1}: {json.dumps(metrics)}", file=sys.stderr)
        summary = {"model": report["model"], "provider": report["provider"], **aggregate(runs)}
        write_atomic(dest / "summary.json", json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2))
    except (InputError, LLMError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
