"""SQLite persistence: voices, jobs, per-segment checkpoints and outputs."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS voices (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'english',
    style TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    source_audio TEXT NOT NULL,
    ref_audio TEXT NOT NULL,
    ref_text TEXT NOT NULL DEFAULT '',
    ref_seconds REAL NOT NULL DEFAULT 0,
    is_default INTEGER NOT NULL DEFAULT 0,
    consent INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    voice_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    status TEXT NOT NULL,           -- queued | running | paused | completed | failed | cancelled
    text TEXT NOT NULL,
    settings TEXT NOT NULL,         -- JSON
    total_segments INTEGER NOT NULL,
    done_segments INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    message TEXT,
    position REAL NOT NULL,
    created_at REAL NOT NULL,
    started_at REAL,
    finished_at REAL,
    output_id TEXT
);

CREATE TABLE IF NOT EXISTS segments (
    job_id TEXT NOT NULL,
    idx INTEGER NOT NULL,
    text TEXT NOT NULL,
    pause_after_ms INTEGER NOT NULL,
    status TEXT NOT NULL,           -- pending | done | failed
    path TEXT,
    duration REAL,
    attempts INTEGER NOT NULL DEFAULT 0,
    seed INTEGER,
    error TEXT,
    gen_seconds REAL,
    PRIMARY KEY (job_id, idx)
);

CREATE TABLE IF NOT EXISTS outputs (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    title TEXT NOT NULL,
    voice_name TEXT NOT NULL,
    model_id TEXT NOT NULL,
    format TEXT NOT NULL,
    path TEXT NOT NULL,
    srt_path TEXT,
    duration REAL NOT NULL,
    size_bytes INTEGER NOT NULL,
    loudness_lufs REAL,
    peaks TEXT,                     -- JSON array used for the waveform preview
    created_at REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status, position);
"""


def new_id() -> str:
    return uuid.uuid4().hex[:12]


class Database:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.executescript(SCHEMA)

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise
            else:
                self._conn.execute("COMMIT")

    def query(self, sql: str, args: tuple = ()) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, args).fetchall()]

    def one(self, sql: str, args: tuple = ()) -> dict[str, Any] | None:
        rows = self.query(sql, args)
        return rows[0] if rows else None

    def execute(self, sql: str, args: tuple = ()) -> None:
        with self._lock:
            self._conn.execute(sql, args)

    # ---- voices -----------------------------------------------------------
    def add_voice(self, **fields: Any) -> dict[str, Any]:
        fields.setdefault("id", new_id())
        fields.setdefault("created_at", time.time())
        cols = ", ".join(fields)
        marks = ", ".join("?" for _ in fields)
        with self.tx() as c:
            if fields.get("is_default"):
                c.execute("UPDATE voices SET is_default = 0")
            c.execute(f"INSERT INTO voices ({cols}) VALUES ({marks})", tuple(fields.values()))
        return self.get_voice(fields["id"])  # type: ignore[return-value]

    def get_voice(self, voice_id: str) -> dict[str, Any] | None:
        return self.one("SELECT * FROM voices WHERE id = ?", (voice_id,))

    def list_voices(self) -> list[dict[str, Any]]:
        return self.query("SELECT * FROM voices ORDER BY is_default DESC, name COLLATE NOCASE")

    def update_voice(self, voice_id: str, **fields: Any) -> None:
        if not fields:
            return
        with self.tx() as c:
            if fields.get("is_default"):
                c.execute("UPDATE voices SET is_default = 0")
            sets = ", ".join(f"{k} = ?" for k in fields)
            c.execute(f"UPDATE voices SET {sets} WHERE id = ?", (*fields.values(), voice_id))

    def delete_voice(self, voice_id: str) -> None:
        self.execute("DELETE FROM voices WHERE id = ?", (voice_id,))

    # ---- jobs -------------------------------------------------------------
    def create_job(
        self,
        *,
        title: str,
        voice_id: str,
        model_id: str,
        text: str,
        settings: dict[str, Any],
        segments: list[tuple[str, int]],
    ) -> dict[str, Any]:
        job_id = new_id()
        now = time.time()
        with self.tx() as c:
            c.execute(
                """INSERT INTO jobs (id, title, voice_id, model_id, status, text, settings,
                   total_segments, position, created_at)
                   VALUES (?, ?, ?, ?, 'queued', ?, ?, ?, ?, ?)""",
                (job_id, title, voice_id, model_id, text, json.dumps(settings), len(segments), now, now),
            )
            c.executemany(
                "INSERT INTO segments (job_id, idx, text, pause_after_ms, status) VALUES (?, ?, ?, ?, 'pending')",
                [(job_id, i, t, p) for i, (t, p) in enumerate(segments)],
            )
        return self.get_job(job_id)  # type: ignore[return-value]

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        job = self.one("SELECT * FROM jobs WHERE id = ?", (job_id,))
        if job:
            job["settings"] = json.loads(job["settings"])
        return job

    def list_jobs(self, include_text: bool = False) -> list[dict[str, Any]]:
        cols = "*" if include_text else (
            "id, title, voice_id, model_id, status, settings, total_segments, done_segments, error, "
            "message, position, created_at, started_at, finished_at, output_id, length(text) AS text_chars"
        )
        jobs = self.query(f"SELECT {cols} FROM jobs ORDER BY created_at DESC LIMIT 200")
        for j in jobs:
            j["settings"] = json.loads(j["settings"])
        return jobs

    def update_job(self, job_id: str, **fields: Any) -> None:
        if "settings" in fields:
            fields["settings"] = json.dumps(fields["settings"])
        sets = ", ".join(f"{k} = ?" for k in fields)
        self.execute(f"UPDATE jobs SET {sets} WHERE id = ?", (*fields.values(), job_id))

    def next_queued_job(self) -> dict[str, Any] | None:
        row = self.one("SELECT id FROM jobs WHERE status = 'queued' ORDER BY position LIMIT 1")
        return self.get_job(row["id"]) if row else None

    def transition(self, job_id: str, from_statuses: tuple[str, ...], **fields: Any) -> bool:
        """Update a job only if it is currently in one of from_statuses."""
        sets = ", ".join(f"{k} = ?" for k in fields)
        marks = ", ".join("?" for _ in from_statuses)
        with self.tx() as c:
            cur = c.execute(
                f"UPDATE jobs SET {sets} WHERE id = ? AND status IN ({marks})",
                (*fields.values(), job_id, *from_statuses),
            )
            return cur.rowcount == 1

    def claim_job(self, job_id: str) -> bool:
        """Atomically move a queued job to running; False if it changed meanwhile."""
        with self.tx() as c:
            cur = c.execute(
                "UPDATE jobs SET status = 'running', started_at = COALESCE(started_at, ?), error = NULL, "
                "message = 'Starting' WHERE id = ? AND status = 'queued'",
                (time.time(), job_id),
            )
            return cur.rowcount == 1

    def delete_job(self, job_id: str) -> None:
        with self.tx() as c:
            c.execute("DELETE FROM segments WHERE job_id = ?", (job_id,))
            c.execute("DELETE FROM jobs WHERE id = ?", (job_id,))

    def recover_interrupted(self) -> int:
        """Jobs left 'running' by a crash or quit are re-queued; checkpoints survive."""
        with self.tx() as c:
            cur = c.execute(
                "UPDATE jobs SET status = 'queued', message = 'Recovered after restart' WHERE status = 'running'"
            )
            return cur.rowcount

    # ---- segments -----------------------------------------------------------
    def segments(self, job_id: str) -> list[dict[str, Any]]:
        return self.query("SELECT * FROM segments WHERE job_id = ? ORDER BY idx", (job_id,))

    def update_segment(self, job_id: str, idx: int, **fields: Any) -> None:
        sets = ", ".join(f"{k} = ?" for k in fields)
        self.execute(f"UPDATE segments SET {sets} WHERE job_id = ? AND idx = ?", (*fields.values(), job_id, idx))

    def count_done(self, job_id: str) -> int:
        row = self.one("SELECT COUNT(*) AS n FROM segments WHERE job_id = ? AND status = 'done'", (job_id,))
        return int(row["n"]) if row else 0

    def reset_failed_segments(self, job_id: str) -> None:
        self.execute(
            "UPDATE segments SET status = 'pending', error = NULL, attempts = 0 WHERE job_id = ? AND status = 'failed'",
            (job_id,),
        )

    # ---- outputs ------------------------------------------------------------
    def add_output(self, **fields: Any) -> dict[str, Any]:
        fields.setdefault("id", new_id())
        fields.setdefault("created_at", time.time())
        if isinstance(fields.get("peaks"), list):
            fields["peaks"] = json.dumps(fields["peaks"])
        cols = ", ".join(fields)
        marks = ", ".join("?" for _ in fields)
        self.execute(f"INSERT INTO outputs ({cols}) VALUES ({marks})", tuple(fields.values()))
        return self.get_output(fields["id"])  # type: ignore[return-value]

    def get_output(self, output_id: str) -> dict[str, Any] | None:
        out = self.one("SELECT * FROM outputs WHERE id = ?", (output_id,))
        if out and out.get("peaks"):
            out["peaks"] = json.loads(out["peaks"])
        return out

    def list_outputs(self) -> list[dict[str, Any]]:
        outs = self.query("SELECT * FROM outputs ORDER BY created_at DESC LIMIT 500")
        for o in outs:
            o["peaks"] = json.loads(o["peaks"]) if o.get("peaks") else []
        return outs

    def delete_output(self, output_id: str) -> None:
        self.execute("DELETE FROM outputs WHERE id = ?", (output_id,))
