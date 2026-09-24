"""DuckDB storage: raw_responses (append-only, deduped by content), postings (upserted), source_runs."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Iterator

import duckdb

from .models import POSTING_COLUMNS, JobPosting, RawResponse

SCHEMA = """
CREATE TABLE IF NOT EXISTS raw_responses (
    id            VARCHAR PRIMARY KEY,   -- sha256(source|url|content_hash)
    source        VARCHAR NOT NULL,
    url           VARCHAR NOT NULL,
    fetched_at    TIMESTAMP NOT NULL,    -- UTC
    status        INTEGER,
    content_type  VARCHAR,
    body          VARCHAR,
    content_hash  VARCHAR NOT NULL,      -- sha256(body)
    query         VARCHAR,
    city          VARCHAR,
    run_id        VARCHAR
);

CREATE TABLE IF NOT EXISTS postings (
    id                 VARCHAR PRIMARY KEY,  -- sha256(source|source_job_id or url)
    canonical_id       VARCHAR,              -- id of the canonical copy (== id if canonical)
    source             VARCHAR NOT NULL,
    source_job_id      VARCHAR,
    source_url         VARCHAR,
    fetched_at         TIMESTAMP,            -- most recent fetch that contained this posting
    first_seen_at      TIMESTAMP,            -- earliest fetch that contained this posting
    posted_at          TIMESTAMP,
    title_raw          VARCHAR,
    title_normalised   VARCHAR,
    company            VARCHAR,
    city               VARCHAR,
    state              VARCHAR,
    locality           VARCHAR,
    location_raw       VARCHAR,
    remote_flag        BOOLEAN,
    experience_min     DOUBLE,               -- years
    experience_max     DOUBLE,
    experience_raw     VARCHAR,
    experience_unknown BOOLEAN,
    salary_min         DOUBLE,               -- INR
    salary_max         DOUBLE,
    salary_period      VARCHAR,              -- month | year | day | hour
    salary_raw         VARCHAR,
    education_raw      VARCHAR,
    employment_type    VARCHAR,
    description_text   VARCHAR,
    language_detected  VARCHAR,              -- en | hi | mixed
    role_family_guess  VARCHAR,
    raw_id             VARCHAR,
    raw_hash           VARCHAR
);

CREATE TABLE IF NOT EXISTS source_runs (
    run_id        VARCHAR,
    source        VARCHAR,
    started_at    TIMESTAMP,
    finished_at   TIMESTAMP,
    status        VARCHAR,   -- ok | blocked | failed | robots_disallowed | disabled | dry_run
    requests      INTEGER,
    raw_new       INTEGER,
    raw_duplicate INTEGER,
    message       VARCHAR
);
"""


class Database:
    def __init__(self, path: str | Path):
        path = str(path)
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.con = duckdb.connect(path)
        self.con.execute(SCHEMA)

    def close(self) -> None:
        self.con.close()

    # ---- raw -------------------------------------------------------------------------
    def insert_raw(self, raw: RawResponse) -> bool:
        """Store a raw response. Returns False if the identical response was already stored."""
        exists = self.con.execute("SELECT 1 FROM raw_responses WHERE id = ?", [raw.id]).fetchone()
        if exists:
            return False
        self.con.execute(
            "INSERT INTO raw_responses VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [raw.id, raw.source, raw.url, raw.fetched_at, raw.status, raw.content_type, raw.body,
             raw.content_hash, raw.query, raw.city, raw.run_id],
        )
        return True

    def iter_raw(self, source: str | None = None) -> Iterator[RawResponse]:
        """Raw responses oldest-first, so later fetches overwrite earlier ones on upsert."""
        sql = "SELECT id, source, url, fetched_at, status, content_type, body, content_hash, query, city, run_id FROM raw_responses"
        params: list = []
        if source:
            sql += " WHERE source = ?"
            params.append(source)
        sql += " ORDER BY fetched_at, id"
        cur = self.con.execute(sql, params)
        cols = [d[0] for d in cur.description]
        while True:
            rows = cur.fetchmany(200)
            if not rows:
                break
            for row in rows:
                yield RawResponse(**dict(zip(cols, row)))

    # ---- postings --------------------------------------------------------------------
    def upsert_postings(self, postings: list[JobPosting]) -> None:
        if not postings:
            return
        # Upsert = replace by id, but keep the earliest first_seen_at ever recorded for that id.
        ids = [p.id for p in postings]
        existing = dict(
            self.con.execute(
                "SELECT id, first_seen_at FROM postings WHERE id IN (SELECT UNNEST(?))", [ids]
            ).fetchall()
        )
        rows = []
        for p in postings:
            old_first = existing.get(p.id)
            if old_first and p.first_seen_at and old_first < p.first_seen_at:
                p = p.model_copy(update={"first_seen_at": old_first})
            rows.append([getattr(p, c) for c in POSTING_COLUMNS])
        placeholders = ", ".join("?" for _ in POSTING_COLUMNS)
        self.con.execute("BEGIN")
        try:
            self.con.execute("DELETE FROM postings WHERE id IN (SELECT UNNEST(?))", [ids])
            self.con.executemany(f"INSERT INTO postings ({', '.join(POSTING_COLUMNS)}) VALUES ({placeholders})", rows)
            self.con.execute("COMMIT")
        except Exception:
            self.con.execute("ROLLBACK")
            raise

    def delete_postings(self, source: str | None = None) -> None:
        if source:
            self.con.execute("DELETE FROM postings WHERE source = ?", [source])
        else:
            self.con.execute("DELETE FROM postings")

    def count(self, table: str) -> int:
        return self.con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    # ---- runs ------------------------------------------------------------------------
    def log_run(self, run_id: str, source: str, started_at: datetime, finished_at: datetime, status: str,
                requests: int, raw_new: int, raw_duplicate: int, message: str | None) -> None:
        self.con.execute(
            "INSERT INTO source_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [run_id, source, started_at, finished_at, status, requests, raw_new, raw_duplicate, message],
        )
