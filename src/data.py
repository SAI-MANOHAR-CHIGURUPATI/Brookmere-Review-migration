"""Loading, validation and normalisation of an input pack."""
import csv
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED = ("claim_id", "region", "doc_id", "doc_revision", "subject", "predicate", "object")
DECISIONS = {"confirmed", "rejected"}
POLARITY = {"positive": "positive", "negative": "negative"}
MAX_INVALID_SHARE = 0.2


class InputError(Exception):
    """The input pack cannot be processed safely."""


def norm(text):
    """Case, spacing and punctuation-insensitive form of a phrase."""
    text = unicodedata.normalize("NFKC", str(text)).casefold().replace("'", "").replace("’", "")
    return " ".join(re.findall(r"\w+", text))


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


@dataclass
class Claim:
    id: str
    region: str
    doc_id: str
    rev: int
    subject: str
    predicate: str
    object: str
    quote: str = ""
    span: tuple = None
    polarity: str = None  # None when the version has no polarity field
    # Derived fields
    asset: str = ""
    pred: str = ""
    obj: str = ""
    obj_is_asset: bool = False
    evidence: str = ""  # original source text the claim points at
    context: str = ""  # sentence(s) around the evidence
    problems: list = field(default_factory=list)
    notes: list = field(default_factory=list)


@dataclass
class Pack:
    sources: dict
    assets: dict  # (region, asset_id) -> row
    renames: list
    old: list
    new: list
    reviews: dict
    changelog: str
    invalid: list = field(default_factory=list)
    fingerprint: str = ""


class Files:
    """Looks up files across one or more input folders; later folders win."""

    def __init__(self, dirs):
        self.dirs = [Path(d) for d in dirs]
        for d in self.dirs:
            if not d.is_dir():
                raise InputError(f"input folder not found: {d}")
        self.seen = {}

    def all(self, name):
        return [d / name for d in self.dirs if (d / name).is_file()]

    def find(self, name):
        found = self.all(name)
        return found[-1] if found else None

    def read(self, path):
        raw = Path(path).read_bytes()
        self.seen[f"{len(self.seen)}:{Path(path).name}"] = hashlib.sha256(raw).hexdigest()
        try:
            return raw.decode("utf-8-sig")
        except UnicodeDecodeError as e:
            raise InputError(f"{path}: not valid UTF-8") from e

    def versions(self):
        found = set()
        for d in self.dirs:
            for p in d.glob("claims_v*.jsonl"):
                m = re.fullmatch(r"claims_v(\d+)\.jsonl", p.name)
                if m:
                    found.add(int(m.group(1)))
        return sorted(found)


def read_jsonl(files, path, invalid):
    rows = []
    for n, line in enumerate(files.read(path).splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError("row is not an object")
            rows.append((n, row))
        except ValueError as e:
            invalid.append({"file": path.name, "line": n, "error": str(e)})
    return rows


def read_csv(files, path, required):
    reader = csv.DictReader(files.read(path).splitlines())
    missing = set(required) - set(reader.fieldnames or [])
    if missing:
        raise InputError(f"{path.name}: missing columns {sorted(missing)}")
    return [{k: (v or "").strip() for k, v in row.items() if k} for row in reader]


def parse_claim(row, has_polarity):
    for k in REQUIRED:
        v = row.get(k)
        if k == "doc_revision":
            if not isinstance(v, int) or isinstance(v, bool):
                raise ValueError("doc_revision must be an integer")
        elif not isinstance(v, str) or not v.strip():
            raise ValueError(f"{k} must be a non-empty string")
    quote = row.get("quote") or ""
    if not isinstance(quote, str):
        raise ValueError("quote must be a string")
    span = row.get("span")
    if span is not None:
        ok = isinstance(span, list) and len(span) == 2 and all(isinstance(i, int) for i in span)
        span = tuple(span) if ok else (-1, -1)
    c = Claim(row["claim_id"], row["region"].strip(), row["doc_id"], row["doc_revision"],
              row["subject"].strip(), row["predicate"].strip(), row["object"].strip(), quote, span)
    if has_polarity:
        c.polarity = POLARITY.get(str(row.get("polarity")).strip().lower(), "unknown")
        if c.polarity == "unknown":
            c.problems.append(f"unrecognised polarity {row.get('polarity')!r}")
    return c


def load_claims(files, version, invalid):
    path = files.find(f"claims_v{version}.jsonl")
    if not path:
        raise InputError(f"claims_v{version}.jsonl not found")
    start = len(invalid)
    rows = read_jsonl(files, path, invalid)
    total = len(rows) + len(invalid) - start
    has_polarity = any("polarity" in r for _, r in rows)
    by_id, dupes = {}, set()
    for n, row in rows:
        try:
            c = parse_claim(row, has_polarity)
        except ValueError as e:
            invalid.append({"file": path.name, "line": n, "claim_id": row.get("claim_id"), "error": str(e)})
            continue
        if c.id in by_id and by_id[c.id] != c:
            dupes.add(c.id)
            invalid.append({"file": path.name, "line": n, "claim_id": c.id, "error": "conflicting duplicate claim_id"})
        by_id[c.id] = c
    bad = len(invalid) - start
    if total and bad / total > MAX_INVALID_SHARE:
        raise InputError(f"{path.name}: {bad} of {total} rows are invalid, e.g. {invalid[start]['error']}")
    return [by_id[i] for i in sorted(by_id) if i not in dupes]


def load_reviews(files, path, invalid):
    reviews = {}
    for n, row in read_jsonl(files, path, invalid):
        if row.get("action", "carry") != "carry":
            continue  # queued rows from an earlier hop carry no decision
        cid, decision = row.get("claim_id"), row.get("decision")
        if not isinstance(cid, str) or not isinstance(decision, str) or decision not in DECISIONS:
            invalid.append({"file": path.name, "line": n, "claim_id": cid, "error": "invalid review"})
            if isinstance(cid, str):
                reviews[cid] = {"decision": "conflict", "provenance": {"origin_claim_id": cid, "hops": []}}
            continue
        prov = row.get("provenance") or {
            "origin_claim_id": cid, "reviewer": row.get("reviewer"),
            "reviewed_at": row.get("reviewed_at"), "note": row.get("note", ""), "hops": []}
        if cid in reviews and reviews[cid]["decision"] != decision:
            decision = "conflict"
        reviews[cid] = {"decision": decision, "provenance": prov}
    return reviews


def load_pack(dirs, v_from, v_to, carried_reviews=None):
    files, invalid = Files(dirs), []
    sources = {}
    paths = files.all("sources.jsonl")
    if not paths:
        raise InputError("sources.jsonl not found")
    for path in paths:
        for n, row in read_jsonl(files, path, invalid):
            if not (isinstance(row.get("doc_id"), str) and isinstance(row.get("revision"), int)
                    and isinstance(row.get("text"), str) and isinstance(row.get("region"), str)):
                invalid.append({"file": path.name, "line": n, "error": "invalid source row"})
                continue
            sources[(row["region"], row["doc_id"], row["revision"])] = row

    assets = {}
    path = files.find("assets.csv")
    if path:
        for row in read_csv(files, path, ("asset_id", "region")):
            assets[(row["region"], row["asset_id"])] = row
    renames = []
    for path in files.all("asset_renames.csv"):
        for row in read_csv(files, path, ("old_id", "new_id", "region")):
            if row not in renames:
                renames.append(row)

    old, new = load_claims(files, v_from, invalid), load_claims(files, v_to, invalid)

    reviews = {}
    if carried_reviews and Path(carried_reviews).is_file():
        reviews.update(load_reviews(files, Path(carried_reviews), invalid))
    fresh = files.find(f"reviews_v{v_from}.jsonl")
    if fresh:
        reviews.update(load_reviews(files, fresh, invalid))  # engineer reviews override carried ones
    elif not carried_reviews or not Path(carried_reviews).is_file():
        raise InputError(f"no reviews for v{v_from}: add reviews_v{v_from}.jsonl or run the previous hop first")

    log = files.find(f"pipeline_changelog_v{v_to}.md")
    changelog = files.read(log) if log else ""
    return Pack(sources, assets, renames, old, new, reviews, changelog, invalid, digest(files.seen))


# ---------- assets ----------

def loose_key(asset_id):
    """'P5' and 'P-05' share a key; 'V-04A' does not match 'V-04'."""
    m = re.fullmatch(r"([a-z]+)[\s_-]*0*(\d+)([a-z]?)", asset_id.casefold())
    return m.groups() if m else None


class Assets:
    def __init__(self, pack):
        self.known = defaultdict(set)
        self.info = pack.assets
        for region, aid in pack.assets:
            self.known[region].add(aid)
        nxt = defaultdict(set)
        for r in pack.renames:
            nxt[(r["region"], r["old_id"])].add(r["new_id"])
            self.known[r["region"]].update((r["old_id"], r["new_id"]))
        self.canon, self.ambiguous = {}, {}
        for (region, start) in sorted(nxt):
            cur, seen = start, {start}
            while (region, cur) in nxt:
                options = nxt[(region, cur)]
                step = next(iter(options))
                if len(options) > 1 or step in seen:
                    group = {(region, s) for s in seen | options}
                    group |= {k for k, g in self.ambiguous.items() if g & group}
                    for k in group:
                        self.ambiguous[k] = group
                    break
                seen.add(step)
                cur = step
            else:
                self.canon[(region, start)] = cur
        self.loose = defaultdict(set)
        for region, ids in self.known.items():
            for aid in ids:
                key = loose_key(aid)
                if key:
                    self.loose[(region, key)].add(self.canonical(region, aid))

    def canonical(self, region, aid):
        return self.canon.get((region, aid), aid)

    def resolve(self, claim):
        region, aid = claim.region, claim.subject
        if (region, aid) in self.ambiguous:
            claim.problems.append(f"asset {aid} has an ambiguous rename")
            return min(a for _, a in self.ambiguous[(region, aid)])  # group them so they reach the queue
        if aid in self.known[region]:
            out = self.canonical(region, aid)
            if out != aid:
                claim.notes.append(f"asset {aid} renamed to {out}")
            return out
        options = self.loose.get((region, loose_key(aid)), set())
        if len(options) == 1:
            out = next(iter(options))
            claim.notes.append(f"informal asset id {aid} read as {out}")
            return out
        return aid

    def rewrite(self, region, text):
        """Replace old asset ids inside text so renamed ids compare equal."""
        for (r, old), new in sorted(self.canon.items(), key=lambda kv: -len(kv[0][1])):
            if r == region and old in text:
                text = re.sub(rf"(?<![\w-]){re.escape(old)}(?![\w-])", new, text)
        return text


# ---------- evidence ----------

BOUNDARY = re.compile(r"[.!?;](?=\s|$)|\n")


def context_of(text, start, end):
    left = 0
    for m in BOUNDARY.finditer(text, 0, start):
        left = m.end()
    body_end = start + len(text[start:end].rstrip(" .!?;\n"))
    m = BOUNDARY.search(text, max(body_end, start))
    return text[left:m.start() if m else len(text)].strip()


def prepare(pack, assets):
    for c in pack.old + pack.new:
        c.asset = assets.resolve(c)
        if c.object in assets.known[c.region]:
            c.obj, c.obj_is_asset = assets.canonical(c.region, c.object), True
            if (c.region, c.object) in assets.ambiguous:
                c.problems.append(f"asset {c.object} has an ambiguous rename")
        else:
            c.obj = norm(c.object)
        doc = pack.sources.get((c.region, c.doc_id, c.rev))
        if doc is None:
            c.problems.append(f"source {c.doc_id} rev {c.rev} not found in region {c.region}")
            c.span, c.evidence, c.context = None, c.quote, c.quote
            continue
        text = doc["text"]
        if c.span is not None and not (0 <= c.span[0] < c.span[1] <= len(text)):
            c.problems.append("span lies outside the source text")
            c.span = None
        if c.span is None and c.quote and text.count(c.quote) == 1:
            i = text.index(c.quote)
            c.span = (i, i + len(c.quote))
        if c.span:
            c.evidence = text[c.span[0]:c.span[1]]
            c.context = context_of(text, *c.span)
        else:
            c.evidence = c.context = c.quote
