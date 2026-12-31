"""Map predicate names that changed between two pipeline versions."""
import re
from collections import Counter, defaultdict

from data import InputError
from llm import BadOutput
from prompts import VOCAB_PROMPT

MIN_SUPPORT = 3
MIN_SHARE = 0.6
LINK = r"\s*(?:->|→|=>|(?:is|was|has been|becomes?|renamed|changed|replaced|now|to|by|as|called|named)\b[\s:]*)+"


def overlap_counts(pack, gone, added):
    """How often a retired and a new predicate describe the same doc, asset and object."""
    index = defaultdict(set)
    for c in pack.new:
        if c.predicate in added:
            index[(c.region, c.doc_id, c.asset, c.obj)].add(c.predicate)
    counts = Counter()
    for c in pack.old:
        if c.predicate in gone:
            for p in index.get((c.region, c.doc_id, c.asset, c.obj), ()):
                counts[(c.predicate, p)] += 1
    return counts


def supported(counts, old, new):
    n = counts[(old, new)]
    by_old = sum(v for (o, _), v in counts.items() if o == old)
    by_new = sum(v for (_, m), v in counts.items() if m == new)
    return n >= MIN_SUPPORT and n / by_old >= MIN_SHARE and n / by_new >= MIN_SHARE


def contradicted(counts, old, new):
    rivals = [v for (o, m), v in counts.items() if (o == old) != (m == new)]
    return bool(rivals) and max(rivals) >= MIN_SUPPORT and max(rivals) > counts[(old, new)]


def parse_changelog(text, gone, added):
    """Find explicit statements such as "`a` is now `b`" or "a -> b"."""
    clean = text.replace("`", "").replace('"', "")
    found = defaultdict(set)
    for o in gone:
        for n in added:
            if re.search(rf"(?<!\w){re.escape(o)}{LINK}{re.escape(n)}(?!\w)", clean, re.I):
                found[o].add(n)
    targets = Counter(n for ns in found.values() for n in ns)
    return {o: next(iter(ns)) for o, ns in found.items() if len(ns) == 1 and targets[next(iter(ns))] == 1}


def examples(claims, pred):
    return sorted({f"{c.subject} {c.predicate} {c.object}" for c in claims if c.predicate == pred})[:3]


def ask_model(llm, pack, gone, added, counts, votes):
    payload = {
        "changelog": pack.changelog[:6000],
        "retired": {p: examples(pack.old, p) for p in sorted(gone)},
        "new": {p: examples(pack.new, p) for p in sorted(added)},
        "co_occurrence": [{"old": o, "new": n, "count": v} for (o, n), v in sorted(counts.items())],
    }

    def validate(ans):
        if not isinstance(ans["mappings"], list):
            raise BadOutput("mappings must be a list")
        return {m["old"]: {"new": m["new"], "reason": str(m.get("reason", ""))[:200]}
                for m in ans["mappings"] if m["old"] in gone and m["new"] in added}

    answers = [llm.ask(VOCAB_PROMPT, payload, validate, sample=i) or {} for i in range(votes)]
    agreed = {}
    for o, m in answers[0].items():
        if all(a.get(o, {}).get("new") == m["new"] for a in answers):
            agreed[o] = m
    return agreed


def map_predicates(pack, manual=None, llm=None, votes=3, use_parser=True):
    old_p, new_p = {c.predicate for c in pack.old}, {c.predicate for c in pack.new}
    gone, added = old_p - new_p, new_p - old_p
    counts = overlap_counts(pack, gone, added)
    mapping = {}

    def accept(o, n, method, why):
        if n in {m["new"] for m in mapping.values()}:
            raise InputError(f"two predicates map to {n}")
        mapping[o] = {"new": n, "method": method, "support": counts[(o, n)], "why": why}
        gone.discard(o)
        added.discard(n)

    for o, n in (manual or {}).items():
        accept(o, n, "manual", "given on the command line")
    if use_parser:
        for o, n in sorted(parse_changelog(pack.changelog, gone, added).items()):
            if not contradicted(counts, o, n):
                accept(o, n, "changelog", "stated in the changelog and consistent with the data")
    if llm and gone and added:
        for o, m in sorted(ask_model(llm, pack, set(gone), set(added), counts, votes).items()):
            if m["new"] in added and supported(counts, o, m["new"]):
                accept(o, m["new"], "llm", m["reason"])

    suggestions = {o: n for (o, n) in sorted(counts) if o in gone and n in added and supported(counts, o, n)}
    for c in pack.old:
        c.pred = mapping[c.predicate]["new"] if c.predicate in mapping else c.predicate
        if c.predicate in mapping:
            c.notes.append(f"predicate {c.predicate} renamed to {c.pred} ({mapping[c.predicate]['method']})")
    for c in pack.new:
        c.pred = c.predicate
    return {"mapping": mapping, "unmapped_old": sorted(gone), "unmapped_new": sorted(added),
            "suggestions": suggestions}
