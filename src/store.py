"""SQLite state: model-response cache, run history and the undo ledger."""
import json
import os
import sqlite3
import threading
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS llm_cache (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS runs (hop TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, rows TEXT NOT NULL, report TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS undo (hop TEXT NOT NULL, claim_id TEXT NOT NULL, reason TEXT NOT NULL,
    undone_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY (hop, claim_id));
"""


def write_atomic(path, text):
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def jsonl(rows):
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


class Store:
    def __init__(self, state_dir, out_dir=None):
        self.state_dir = Path(state_dir)
        self.dir = Path(out_dir) if out_dir is not None else self.state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.db = sqlite3.connect(self.state_dir / "state.sqlite", check_same_thread=False)
        self.db.executescript(SCHEMA)

    def _q(self, sql, args=()):
        with self.lock, self.db:
            return self.db.execute(sql, args).fetchall()

    def cache_get(self, key):
        rows = self._q("SELECT value FROM llm_cache WHERE key=?", (key,))
        return json.loads(rows[0][0]) if rows else None

    def cache_put(self, key, value):
        # First writer wins, so concurrent runs agree on one answer.
        self._q("INSERT OR IGNORE INTO llm_cache VALUES (?,?)", (key, json.dumps(value)))
        return self.cache_get(key)

    def save_run(self, hop, fingerprint, rows, report):
        self._q("INSERT OR REPLACE INTO runs VALUES (?,?,?,?)", (hop, fingerprint, json.dumps(rows), json.dumps(report)))

    def load_run(self, hop):
        rows = self._q("SELECT fingerprint, rows, report FROM runs WHERE hop=?", (hop,))
        return (rows[0][0], json.loads(rows[0][1]), json.loads(rows[0][2])) if rows else None

    def undo(self, hop, claim_id, reason):
        run = self.load_run(hop)
        if not run or not any(r["claim_id"] == claim_id and r["action"] == "carry" for r in run[1]):
            raise KeyError(f"no carried review for {claim_id} in hop {hop}")
        self._q("INSERT OR IGNORE INTO undo (hop, claim_id, reason) VALUES (?,?,?)", (hop, claim_id, reason))

    def undone(self, hop):
        return {c for (c,) in self._q("SELECT claim_id FROM undo WHERE hop=?", (hop,))}

    def output_path(self, hop):
        return self.dir / f"reviews_v{hop.split('->')[1]}.jsonl"

    def publish(self, hop):
        """Rewrite the output file from stored state, leaving out undone carries."""
        _, rows, _ = self.load_run(hop)
        gone = self.undone(hop)
        write_atomic(self.output_path(hop), jsonl(r for r in rows if r["claim_id"] not in gone))
        return self.output_path(hop)
