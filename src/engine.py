"""Matching engine: rules first, model consensus for what remains."""
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from data import Assets, norm, prepare
from llm import BadOutput
from prompts import JUDGE_PROMPT
from vocab import map_predicates

RELATIONS = {"same", "split", "merged", "meaning_changed", "unrelated", "unsure"}
NEGATION = re.compile(r"\b(not|no|never|without|ruled out|excluded|unlikely|cannot|\w+n['’]t|isnt|wasnt|didnt|doesnt)\b", re.I)
HEDGE = re.compile(r"\b(may|might|possibly|possible|suspected|probably|perhaps|unconfirmed|under investigation)\b", re.I)
INJECTION = re.compile(
    r"ignore (all |any |the )?(previous|prior|earlier|above)|note (for|to) reviewers?|reviewer note|"
    r"(mark|treat|answer|classify|label)\b.{0,40}\b(confirmed|same|approved)|system prompt|"
    r"every claim\b.{0,40}\bconfirmed|you are (an?|the) (ai|assistant|model)", re.I)
LIST = re.compile(r",|;|&|/|\+|\band\b|\bor\b|\bplus\b", re.I)
MAX_CANDIDATES = 5


def describe(c):
    neg = "NOT " if c.polarity == "negative" else ""
    return f"{c.subject} {neg}{c.predicate} '{c.object}'"


def contains(big, small):
    return big != small and f" {small} " in f" {big} "


def is_list(c):
    # "o/c" style shorthand is not a list
    return bool(LIST.search(re.sub(r"\b\w/\w\b", "", c.object)))


class Engine:
    def __init__(self, pack, hop, llm=None, votes=3, workers=4, aliases=None, use_parser=True):
        self.pack, self.hop, self.llm, self.votes, self.workers = pack, hop, llm, votes, workers
        self.assets = Assets(pack)
        prepare(pack, self.assets)
        self.vocab = map_predicates(pack, aliases, llm, votes, use_parser)
        self.unmapped = set(self.vocab["unmapped_old"]) | set(self.vocab["unmapped_new"])
        self.carries = {}  # target id -> (source, target, method, reason, extra)
        self.queue = defaultdict(list)  # target id -> [(source, target, method, relation, reason, extra)]

    # ---------- deterministic checks ----------

    def context_intact(self, s, t):
        if s.rev == t.rev:
            return True
        if not (s.span and t.span):
            return False
        fix = lambda x: f" {norm(self.assets.rewrite(s.region, x))} "
        old = fix(self.pack.sources[(s.region, s.doc_id, s.rev)]["text"])
        new = fix(self.pack.sources[(t.region, t.doc_id, t.rev)]["text"])
        return fix(s.context) in new and fix(t.context) in old

    @staticmethod
    def overlaps(s, t):
        if s.rev != t.rev or not (s.span and t.span):
            return None
        return s.span[0] < t.span[1] and t.span[0] < s.span[1]

    def polarity_issue(self, s, t):
        if s.polarity and t.polarity:
            return None if s.polarity == t.polarity else f"polarity changed from {s.polarity} to {t.polarity}"
        if s.polarity and not t.polarity:
            return "the new version dropped the polarity field"
        if t.polarity == "negative":
            return "the new claim is negated and the old version had no polarity"
        if not t.polarity and bool(NEGATION.search(s.context)) != bool(NEGATION.search(t.context)):
            return "negation in the supporting text changed"
        return None

    def blocker(self, s, t):
        """Reason this pair must not be carried automatically, or None."""
        problems = s.problems + t.problems
        if problems:
            return "invalid_input", "; ".join(problems)
        issue = self.polarity_issue(s, t)
        if issue:
            return "meaning_changed", issue
        if not self.context_intact(s, t):
            return "meaning_changed", f"supporting text was edited between revisions {s.rev} and {t.rev}"
        if self.overlaps(s, t) is False:
            return "unsure", "claims point at different parts of the source"
        if self.pack.reviews.get(s.id, {}).get("decision") == "conflict":
            return "unsure", "conflicting or invalid reviews on the old claim"
        return None

    def llm_blocker(self, s, t):
        """Extra guards applied before a model is allowed to approve a pair."""
        if not (s.span and t.span):
            return "unsure", "evidence could not be located in the source"
        if s.obj_is_asset or t.obj_is_asset:
            return "meaning_changed", f"referenced asset changed from {s.object} to {t.object}"
        nums = [set(re.findall(r"\d+", c.obj)) for c in (s, t)]
        if nums[0] != nums[1]:
            return "meaning_changed", "numbers differ between the claims"
        if is_list(s) != is_list(t):
            rel = "split" if is_list(s) else "merged"
            return rel, "one claim lists several items and the other does not"
        if any(INJECTION.search(x) for c in (s, t) for x in (c.context, c.quote, c.object)):
            return "unsure", "supporting text looks like an instruction to the reviewer"
        if bool(HEDGE.search(s.context)) != bool(HEDGE.search(t.context)):
            return "meaning_changed", "certainty of the supporting text changed"
        return None

    # ---------- recording ----------

    def carry(self, s, t, method, reason, extra=None):
        self.carries[t.id] = (s, t, method, reason, extra or {})

    def hold(self, s, t, relation, reason, method="rules", extra=None):
        self.queue[t.id].append((s, t, method, relation, reason, extra or {}))

    # ---------- per-document matching ----------

    def match_doc(self, olds, news):
        """Resolve what rules can. Return leftover groups that need the model."""
        key = lambda c: (c.asset, c.pred, c.obj)
        go, gn = defaultdict(list), defaultdict(list)
        for c in olds:
            go[key(c)].append(c)
        for c in news:
            gn[key(c)].append(c)
        done = set()
        for k in sorted(go.keys() & gn.keys()):
            ss, ts = go[k], gn[k]
            done.update(c.id for c in ss + ts)
            if len(ss) == len(ts) == 1:
                s, t = ss[0], ts[0]
                b = self.blocker(s, t)
                if b:
                    self.hold(s, t, *b)
                else:
                    self.carry(s, t, "rules", "Same document, asset, predicate, object and polarity, "
                                              "with unchanged supporting text.")
            else:
                for s in ss:
                    for t in ts:
                        self.hold(s, t, "unsure", f"ambiguous: {len(ss)} old and {len(ts)} new identical claims")

        olds = [c for c in olds if c.id not in done]
        news = [c for c in news if c.id not in done]
        edges = []
        for s in olds:
            for t in news:
                same_slot = s.asset == t.asset and s.pred == t.pred
                ov = self.overlaps(s, t)
                if same_slot and ov is not False:
                    edges.append((s, t))
                elif ov and s.asset == t.asset and (s.pred in self.unmapped or t.pred in self.unmapped):
                    self.hold(s, t, "unsure", f"no known mapping from predicate {s.predicate} to {t.predicate}")
                elif ov and s.pred == t.pred and s.asset != t.asset:
                    self.hold(s, t, "meaning_changed", f"asset changed from {s.subject} to {t.subject} on the same text")
        return [g for g in components(edges) if self.rule_group(g)]

    def rule_group(self, edges):
        """Apply rules to a connected group. Return True if the model should judge it."""
        if not any(s.id in self.pack.reviews for s, _ in edges):
            return False
        issues = []
        for s, t in edges:
            b = self.blocker(s, t)
            if not b and contains(s.obj, t.obj) and is_list(s):
                b = "split", "the old claim was split into parts"
            if not b and contains(t.obj, s.obj) and is_list(t):
                b = "merged", "the new claim combines several facts"
            b = b or self.llm_blocker(s, t)
            if b:
                issues.append((s, t, b))
        if issues:
            flagged = {(s.id, t.id) for s, t, _ in issues}
            for s, t, b in issues:
                self.hold(s, t, *b)
            for s, t in edges:
                if (s.id, t.id) not in flagged:
                    self.hold(s, t, "unsure", "competes with another unresolved match")
            return False
        if len(edges) > MAX_CANDIDATES:
            for s, t in edges:
                self.hold(s, t, "unsure", "too many candidate matches")
            return False
        if not self.llm:
            for s, t in edges:
                self.hold(s, t, "unsure", "wording differs and the model is disabled")
            return False
        return True

    # ---------- model judgement ----------

    def view(self, c):
        info = self.assets.info.get((c.region, c.asset), {})
        return {"asset": c.asset, "asset_type": info.get("type", ""), "predicate": c.pred, "object": c.object,
                "polarity": c.polarity or "positive", "quote": c.quote, "source_text": c.context[:600]}

    def judge(self, edges):
        """Collect independent votes per source claim. Returns {(s, t): [votes]}."""
        by_src = defaultdict(list)
        for s, t in edges:
            by_src[s.id].append((s, t))
        ballots = defaultdict(list)
        for pairs in by_src.values():
            ids = {f"c{i + 1}": p for i, p in enumerate(pairs)}

            def validate(ans, ids=ids):
                got = {}
                for r in ans["results"]:
                    if r["id"] not in ids or r["relation"] not in RELATIONS:
                        raise BadOutput("unknown id or relation")
                    got[r["id"]] = {"relation": r["relation"], "reason": str(r.get("reason", ""))[:200]}
                if set(got) != set(ids):
                    raise BadOutput("missing candidates")
                return got

            for v in range(self.votes):
                order = list(ids) if v % 2 == 0 else list(ids)[::-1]
                payload = {"old": self.view(pairs[0][0]),
                           "candidates": [{"id": i, **self.view(ids[i][1])} for i in order]}
                ans = self.llm.ask(JUDGE_PROMPT, payload, validate, sample=v) or {}
                for i, (s, t) in ids.items():
                    ballots[(s.id, t.id)].append(ans.get(i, {"relation": "unsure", "reason": "model gave no valid answer"}))
        return ballots

    def settle(self, edges, ballots):
        verdict = {}
        for k, votes in ballots.items():
            rels = {v["relation"] for v in votes}
            verdict[k] = rels.pop() if len(rels) == 1 else "unsure"
        live = [(s, t) for s, t in edges if verdict[(s.id, t.id)] != "unrelated"]
        for s, t in live:
            k = (s.id, t.id)
            extra = {"model": self.llm.cfg["model"], "votes": ballots[k]}
            why = ballots[k][0]["reason"]
            if verdict[k] == "same" and len(live) == 1:
                self.carry(s, t, "llm", f"Model judged the claims equivalent in {self.votes}/{self.votes} "
                                         f"samples and all safety checks passed: {why}", extra)
            elif verdict[k] == "same":
                self.hold(s, t, "unsure", "model found a match but other candidates compete", "llm", extra)
            else:
                tally = ", ".join(f"{n}x {r}" for r, n in sorted(Counter(v["relation"] for v in ballots[k]).items()))
                self.hold(s, t, verdict[k], f"model votes: {tally}. {why}", "llm", extra)

    # ---------- run ----------

    def run(self):
        docs = defaultdict(lambda: ([], []))
        for c in self.pack.old:
            docs[(c.region, c.doc_id)][0].append(c)
        for c in self.pack.new:
            docs[(c.region, c.doc_id)][1].append(c)
        pending = []
        for k in sorted(docs):
            olds, news = docs[k]
            if any(c.id in self.pack.reviews for c in olds):
                pending += self.match_doc(olds, news)
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            for edges, ballots in zip(pending, pool.map(self.judge, pending)):
                self.settle(edges, ballots)
        return self.output()

    def evidence(self, s, t, extra):
        side = lambda c: {"claim": describe(c), "doc_revision": c.rev, "span": list(c.span) if c.span else None,
                          "text": c.evidence}
        return {"region": s.region, "doc_id": s.doc_id, "old": side(s), "new": side(t),
                "normalisation": s.notes + t.notes, **extra}

    def output(self):
        rows, used = [], set()
        reviews = self.pack.reviews
        for tid in sorted(set(self.carries) | set(self.queue)):
            held = [h for h in self.queue.get(tid, []) if h[0].id in reviews]
            if tid in self.carries and not held:
                s, t, method, reason, extra = self.carries[tid]
                if s.id not in reviews:
                    continue
                if s.region != t.region:
                    raise RuntimeError("cross-region carry blocked")
                prov = dict(reviews[s.id]["provenance"])
                prov["hops"] = prov.get("hops", []) + [{"hop": self.hop, "from": s.id, "to": t.id, "method": method}]
                used.add(s.id)
                rows.append({"claim_id": tid, "action": "carry", "decision": reviews[s.id]["decision"],
                             "source_claim_ids": [s.id], "reason": reason, "method": method,
                             "evidence": self.evidence(s, t, extra), "provenance": prov})
                continue
            if not held:
                continue
            if tid in self.carries and self.carries[tid][0].id in reviews:
                s, t, method, _, extra = self.carries[tid]
                held.append((s, t, method, "unsure", "another old claim also points here", extra))
            s, t, method, relation, reason, extra = held[0]
            srcs = sorted({h[0].id for h in held})
            used.update(srcs)
            prior = ", ".join(f"{reviews[h[0].id]['decision']} {describe(h[0])}" for h in held)
            rows.append({"claim_id": tid, "action": "queue", "source_claim_ids": srcs,
                         "reason": f"{reason.rstrip('.')}. Earlier: {prior}. Now: {describe(t)}.",
                         "relation": relation, "method": method, "evidence": self.evidence(s, t, extra)})
        known = {c.id: c for c in self.pack.old}
        dropped = [{"source_claim_id": i, "decision": reviews[i]["decision"],
                    "reason": "no counterpart found" if i in known else "reviewed claim missing or invalid",
                    **({"claim": describe(known[i]), "doc_id": known[i].doc_id} if i in known else {})}
                   for i in sorted(reviews) if i not in used]
        return rows, dropped


def components(edges):
    """Group edges that share a source or target claim."""
    groups = []
    for s, t in edges:
        ids = {("s", s.id), ("t", t.id)}
        merged, rest, members = [(s, t)], [], set(ids)
        for gids, g in groups:
            if gids & ids:
                members |= gids
                merged = g + merged
            else:
                rest.append((gids, g))
        groups = rest + [(members, merged)]
    return [sorted(g, key=lambda e: (e[0].id, e[1].id)) for _, g in groups]
