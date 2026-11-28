"""Per-fig records and batches.

Uses the App Lab Database-SQL brick (SQLStore) on the UNO Q and the standard
sqlite3 module elsewhere. Both are SQLite underneath, so the schema and the
exported CSV are identical.
"""
from __future__ import annotations

import csv
import io
import logging
import os
import sqlite3
import threading
import time
from pathlib import Path

log = logging.getLogger(__name__)

FIG_COLUMNS = {
    "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
    "batch_id": "INTEGER",
    "seq": "INTEGER",
    "ts": "REAL",
    "verdict": "TEXT",          # CLEAN / SUSPICIOUS
    "model_verdict": "TEXT",    # what the model said (empty if timed out)
    "forced": "INTEGER",        # 1 = rejected by timeout / fault, not by the model
    "reason": "TEXT",
    "fluo_regions": "INTEGER",
    "max_fluo_conf": "REAL",
    "decision_ms": "REAL",      # last frame -> verdict sent
    "cycle_ms": "REAL",         # first frame request -> fig dropped
    "image": "TEXT",            # file name in media_dir
}
BATCH_COLUMNS = {
    "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
    "name": "TEXT",
    "started": "REAL",
}
CSV_FIELDS = ["batch", "seq", "time", "verdict", "model_verdict", "forced", "reason",
              "fluo_regions", "max_fluo_conf", "decision_ms", "cycle_ms", "image"]


class RecordStore:
    def __init__(self, data_dir: str, platform: str = "sim") -> None:
        Path(data_dir).mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(os.path.join(data_dir, "afla.db"), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock, self._db:
            for name, cols in (("batches", BATCH_COLUMNS), ("figs", FIG_COLUMNS)):
                spec = ", ".join(f"{k} {v}" for k, v in cols.items())
                self._db.execute(f"CREATE TABLE IF NOT EXISTS {name} ({spec})")
        self.batch_id = self._latest_batch() or self.new_batch("default")

    def _latest_batch(self) -> int | None:
        row = self._db.execute("SELECT id FROM batches ORDER BY id DESC LIMIT 1").fetchone()
        return row["id"] if row else None

    def new_batch(self, name: str) -> int:
        with self._lock, self._db:
            cur = self._db.execute("INSERT INTO batches (name, started) VALUES (?, ?)",
                                   (name or time.strftime("batch-%Y%m%d-%H%M%S"), time.time()))
            self.batch_id = cur.lastrowid
        log.info("new batch %s (#%d)", name, self.batch_id)
        return self.batch_id

    def add_fig(self, **values) -> int:
        values.setdefault("batch_id", self.batch_id)
        values.setdefault("ts", time.time())
        keys = [k for k in values if k in FIG_COLUMNS and k != "id"]
        with self._lock, self._db:
            cur = self._db.execute(
                f"INSERT INTO figs ({', '.join(keys)}) VALUES ({', '.join('?' * len(keys))})",
                [values[k] for k in keys])
            return cur.lastrowid

    def figs(self, batch_id: int | None = None, limit: int = 50) -> list[dict]:
        batch_id = batch_id or self.batch_id
        with self._lock:
            rows = self._db.execute(
                "SELECT * FROM figs WHERE batch_id = ? ORDER BY id DESC LIMIT ?",
                (batch_id, limit)).fetchall()
        return [dict(r) for r in rows]

    def batches(self) -> list[dict]:
        with self._lock:
            rows = self._db.execute(
                "SELECT b.id, b.name, b.started, COUNT(f.id) AS figs, "
                "SUM(f.verdict = 'SUSPICIOUS') AS suspicious "
                "FROM batches b LEFT JOIN figs f ON f.batch_id = b.id "
                "GROUP BY b.id ORDER BY b.id DESC").fetchall()
        return [dict(r) for r in rows]

    def summary(self, batch_id: int | None = None) -> dict:
        batch_id = batch_id or self.batch_id
        with self._lock:
            r = self._db.execute(
                "SELECT COUNT(*) AS total, SUM(verdict = 'CLEAN') AS clean, "
                "SUM(verdict = 'SUSPICIOUS') AS suspicious, SUM(forced) AS forced, "
                "AVG(decision_ms) AS avg_decision_ms, AVG(cycle_ms) AS avg_cycle_ms "
                "FROM figs WHERE batch_id = ?", (batch_id,)).fetchone()
        d = {k: (r[k] or 0) for k in r.keys()}
        d["reject_rate"] = (d["suspicious"] / d["total"]) if d["total"] else 0.0
        d["batch_id"] = batch_id
        return d

    def csv(self, batch_id: int | None = None) -> str:
        batch_id = batch_id or self.batch_id
        with self._lock:
            rows = self._db.execute(
                "SELECT f.*, b.name AS batch FROM figs f JOIN batches b ON b.id = f.batch_id "
                "WHERE batch_id = ? ORDER BY f.id", (batch_id,)).fetchall()
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=CSV_FIELDS)
        w.writeheader()
        for r in rows:
            d = dict(r)
            d["time"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(d["ts"]))
            w.writerow({k: d.get(k) for k in CSV_FIELDS})
        return buf.getvalue()
