"""Command-line interface."""
import argparse
import json
import sys
import time
import uuid
from collections import Counter
from pathlib import Path

from data import Files, InputError, load_pack
from engine import Engine
from llm import LLM, LLMError, config_from_env, load_env
from store import Store, write_atomic

ROOT = Path(__file__).resolve().parents[1]
NO_USAGE = {"calls": 0, "cached_calls": 0, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0, "model_seconds": 0.0}


def pack_base(args):
    return ROOT / "data" / "live" if getattr(args, "live", False) else ROOT / "data"


def version_raw(n, args=None):
    return pack_base(args) / f"v{n}" / "raw"


def version_processed(n, args=None):
    return pack_base(args) / f"v{n}" / "processed"


def make_llm(args, store, namespace="main"):
    if args.no_llm:
        return None
    return LLM(config_from_env(load_env(ROOT / ".env")), store, namespace, args.temperature)


def resolve(args):
    if not args.data:
        target = args.v_to or 2
        if target >= 3 and not getattr(args, "live", False):
            raise InputError("version 3 is a live-demo hop; pass --live and put the files in data/live/v3/raw")
        args.data = [str(version_raw(2, args))]
        args.data.extend(str(version_raw(v, args)) for v in range(3, target + 1))
    versions = Files(args.data).versions()
    if len(versions) < 2 and not (args.v_from and args.v_to):
        raise InputError("need at least two claims_vN.jsonl files")
    args.v_to = args.v_to or versions[-1]
    args.v_from = args.v_from or max((v for v in versions if v < args.v_to), default=args.v_to - 1)
    if args.v_to <= args.v_from:
        raise InputError("--to must be greater than --from")
    return f"{args.v_from}->{args.v_to}"


def apply_out(args):
    if not getattr(args, "out", None):
        args.out = str(version_processed(args.v_to or 2, args))


def apply_state(args):
    if not getattr(args, "state", None):
        live = getattr(args, "live", False)
        args.state = str(ROOT / ".cache" / "live" if live else ROOT / ".cache")


def carried_reviews(args):
    here = Path(args.out) / f"reviews_v{args.v_from}.jsonl"
    if here.is_file():
        return here
    out = Path(args.out)
    if out.name == "processed":
        return out.parent.parent / f"v{args.v_from}" / "processed" / f"reviews_v{args.v_from}.jsonl"
    return version_processed(args.v_from, args) / f"reviews_v{args.v_from}.jsonl"


def parse_aliases(items):
    out = {}
    for item in items or []:
        old, sep, new = item.partition("=")
        if not sep or not old or not new:
            raise InputError(f"--alias expects old=new, got {item!r}")
        out[old] = new
    return out


def execute(args, hop, llm, carried=None, use_parser=True):
    t0 = time.monotonic()
    pack = load_pack(args.data, args.v_from, args.v_to, carried)
    engine = Engine(pack, hop, llm, args.votes, args.workers, parse_aliases(args.alias), use_parser)
    rows, dropped = engine.run()
    counts = Counter(f"{r['action']}_{r['method']}" for r in rows)
    report = {"hop": hop, "model": llm.cfg["model"] if llm else None, "provider": llm.cfg["provider"] if llm else None,
              "votes": args.votes if llm else 0, "source_claims": len(pack.old), "target_claims": len(pack.new),
              "reviews_in": len(pack.reviews), "carried": sum(r["action"] == "carry" for r in rows),
              "queued": sum(r["action"] == "queue" for r in rows), "dropped": len(dropped),
              "by_method": dict(sorted(counts.items())), "vocabulary": engine.vocab,
              "invalid_inputs": len(pack.invalid), "llm": dict(llm.usage) if llm else dict(NO_USAGE),
              "seconds": round(time.monotonic() - t0, 3)}
    return pack, rows, dropped, report


def open_store(args):
    return Store(args.state, args.out)


def cmd_run(args):
    hop = resolve(args)
    apply_out(args)
    apply_state(args)
    store = open_store(args)
    llm = make_llm(args, store)
    carried = carried_reviews(args)
    pack, rows, dropped, report = execute(args, hop, llm, carried)
    store.save_run(hop, pack.fingerprint, rows, report)
    path = store.publish(hop)
    report["output"] = str(path)
    report["undone"] = len(store.undone(hop))
    report_path = Path(args.out) / f"report_v{args.v_to}.json"
    write_atomic(report_path, json.dumps(report, indent=2) + "\n")
    report["report"] = str(report_path)
    print(json.dumps(report, indent=2))
    unmapped = report["vocabulary"]["unmapped_old"]
    if unmapped:
        print(f"warning: unmapped predicates {unmapped}; pass --alias old=new if they were renamed",
              file=sys.stderr)


def cmd_undo(args):
    apply_out(args)
    apply_state(args)
    store = open_store(args)
    hop = f"{args.v_from}->{args.v_to}"
    try:
        store.undo(hop, args.claim_id, args.reason)
    except KeyError as e:
        raise InputError(e.args[0]) from e
    print(f"undid {args.claim_id}; rewrote {store.publish(hop)}")


def cmd_explain(args):
    apply_out(args)
    apply_state(args)
    run = open_store(args).load_run(f"{args.v_from}->{args.v_to}")
    for r in run[1] if run else []:
        if args.claim_id in [r["claim_id"], *r["source_claim_ids"]]:
            print(json.dumps(r, indent=2, ensure_ascii=False))
            return
    raise InputError(f"no output row involves {args.claim_id}")


def cmd_check(args):
    apply_state(args)
    cfg = config_from_env(load_env(ROOT / ".env"))
    llm = LLM(cfg, Store(args.state), namespace=uuid.uuid4().hex)
    ans = llm.ask('Reply with JSON only: {"ok": true}', {"ping": 1}, lambda a: {"ok": a["ok"] is True})
    if not ans or not ans["ok"]:
        raise LLMError(f"reached {cfg['provider']} but {cfg['model']} did not return valid JSON")
    print(f"ok: {cfg['model']} via {cfg['provider']}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="python3 src/cli.py", description="Carry engineer reviews between pipeline versions.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_, out=True):
        sp = sub.add_parser(name, help=help_)
        sp.set_defaults(fn=fn)
        if out:
            sp.add_argument("--out", default=None, help="folder for reviews_vN.jsonl")
            sp.add_argument("--state", default=None, help=argparse.SUPPRESS)
            sp.add_argument("--live", action="store_true", help="use data/live folders for the demo packs")
        return sp

    def pipeline(sp):
        sp.add_argument("--data", action="append", help="input folder; repeat to layer a later pack on top")
        sp.add_argument("--from", dest="v_from", type=int)
        sp.add_argument("--to", dest="v_to", type=int)
        sp.add_argument("--no-llm", action="store_true", help="skip the model; reworded claims are queued")
        sp.add_argument("--votes", type=int, default=3, help="model samples that must agree")
        sp.add_argument("--temperature", type=float, default=0.6)
        sp.add_argument("--workers", type=int, default=4)
        sp.add_argument("--alias", action="append", metavar="OLD=NEW", help="manual predicate rename")

    pipeline(add("run", cmd_run, "carry reviews to the next version"))
    add("check", cmd_check, "verify the API key and model")
    for name, fn, h in (("undo", cmd_undo, "withdraw a carried review"), ("explain", cmd_explain, "show evidence")):
        sp = add(name, fn, h)
        sp.add_argument("claim_id")
        sp.add_argument("--from", dest="v_from", type=int, default=1)
        sp.add_argument("--to", dest="v_to", type=int, default=2)
        if name == "undo":
            sp.add_argument("--reason", required=True)

    args = p.parse_args(argv)
    if getattr(args, "votes", 1) < 1 or getattr(args, "workers", 1) < 1:
        p.error("--votes and --workers must be at least 1")
    try:
        args.fn(args)
    except (InputError, LLMError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
