"""DuckDB storage.

Jobs:    raw_responses (append-only, deduped by content), postings (upserted), source_runs.
Courses: course_raw_responses (same shape as raw_responses, kept in a SEPARATE table so the
         job `parse` never sees course bodies and source names cannot collide), courses
         (upserted), course_source_runs.
Tagger:  posting_skills, posting_roles, course_skills, course_fields (rebuilt by `tag`).
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Iterator

import duckdb

from .courses.models import COURSE_DB_COLUMNS, COURSE_JSON_COLUMNS, CourseRecord
from .models import POSTING_COLUMNS, JobPosting, RawResponse

RAW_TABLES = ("raw_responses", "course_raw_responses")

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
    raw_hash           VARCHAR,
    skills_listed      VARCHAR               -- JSON list of skill tags shown on the posting (firecrawl_jobs)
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

CREATE TABLE IF NOT EXISTS course_raw_responses (
    id            VARCHAR PRIMARY KEY,   -- sha256(source|url|content_hash)
    source        VARCHAR NOT NULL,
    url           VARCHAR NOT NULL,
    fetched_at    TIMESTAMP NOT NULL,    -- UTC
    status        INTEGER,
    content_type  VARCHAR,
    body          VARCHAR,
    content_hash  VARCHAR NOT NULL,
    query         VARCHAR,               -- search term / filter label
    city          VARCHAR,               -- unused for courses (kept for the shared RawResponse model)
    run_id        VARCHAR
);

CREATE TABLE IF NOT EXISTS courses (
    id                  VARCHAR PRIMARY KEY,  -- <source>_<source_course_id>
    title               VARCHAR,              -- JSON {en, hi}
    provider            VARCHAR,
    url                 VARCHAR,
    cost_inr            INTEGER,              -- 0 = free, NULL = unknown
    cost_note           VARCHAR,              -- JSON {en, hi}
    total_hours         DOUBLE,
    languages           VARCHAR,              -- JSON list (en|hi) or NULL = unknown
    device              VARCHAR,              -- phone | computer | NULL
    credential          VARCHAR,              -- JSON {en, hi}
    recognition         VARCHAR,              -- government | industry | university | completion
    prerequisites       VARCHAR,              -- JSON list
    free_alternative_id VARCHAR,
    why_paid            VARCHAR,              -- JSON {en, hi}
    level               INTEGER,              -- 1..3
    source              VARCHAR NOT NULL,
    source_url          VARCHAR,
    verified            BOOLEAN,
    verified_at         DATE,
    notes               VARCHAR,
    description         VARCHAR,
    fetched_at          TIMESTAMP,
    raw_hash            VARCHAR,
    source_course_id    VARCHAR,
    raw_id              VARCHAR,
    first_seen_at       TIMESTAMP,
    search_term         VARCHAR,
    price_raw           VARCHAR,
    duration_raw        VARCHAR,
    language_raw        VARCHAR,
    level_raw           VARCHAR
);

CREATE TABLE IF NOT EXISTS course_source_runs (
    run_id        VARCHAR,
    source        VARCHAR,
    started_at    TIMESTAMP,
    finished_at   TIMESTAMP,
    status        VARCHAR,   -- ok | blocked | failed | robots_disallowed | disabled | skipped | capped | dry_run
    requests      INTEGER,
    raw_new       INTEGER,
    raw_duplicate INTEGER,
    message       VARCHAR
);

CREATE TABLE IF NOT EXISTS posting_skills (posting_id VARCHAR, skill_id VARCHAR, confidence DOUBLE);
CREATE TABLE IF NOT EXISTS posting_roles (posting_id VARCHAR, role_id VARCHAR, score DOUBLE, method VARCHAR);
CREATE TABLE IF NOT EXISTS course_skills (course_id VARCHAR, skill_id VARCHAR, confidence DOUBLE);
CREATE TABLE IF NOT EXISTS course_fields (course_id VARCHAR, field_id VARCHAR);

-- Job-portal "N live X jobs in <city>" counts copied from web-search excerpts (seed files, parallel_jobs).
-- A future demand signal only: NOT used by role_demand/skill_demand.
CREATE TABLE IF NOT EXISTS portal_counts (
    raw_id      VARCHAR,      -- raw_responses.id of the seed file it came from
    city        VARCHAR,      -- city as written in the seed ("lucknow")
    role_id     VARCHAR,
    domain      VARCHAR,
    url         VARCHAR,
    count       INTEGER,
    text        VARCHAR,
    fetched_at  TIMESTAMP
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
        # Migrations for databases created by older versions.
        self.con.execute("ALTER TABLE postings ADD COLUMN IF NOT EXISTS skills_listed VARCHAR")

    def replace_portal_counts(self, raw_id: str, rows: list[dict]) -> int:
        """Replace the portal_counts rows of one seed raw (idempotent re-import)."""
        self.con.execute("DELETE FROM portal_counts WHERE raw_id = ?", [raw_id])
        for r in rows:
            self.con.execute("INSERT INTO portal_counts VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                             [raw_id, r.get("city"), r.get("role_id"), r.get("domain"), r.get("url"), r.get("count"),
                              r.get("text"), r.get("fetched_at")])
        return len(rows)

    def close(self) -> None:
        self.con.close()

    # ---- raw -------------------------------------------------------------------------
    def insert_raw(self, raw: RawResponse, table: str = "raw_responses") -> bool:
        """Store a raw response. Returns False if the identical response was already stored."""
        assert table in RAW_TABLES, table
        exists = self.con.execute(f"SELECT 1 FROM {table} WHERE id = ?", [raw.id]).fetchone()
        if exists:
            return False
        self.con.execute(
            f"INSERT INTO {table} VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [raw.id, raw.source, raw.url, raw.fetched_at, raw.status, raw.content_type, raw.body,
             raw.content_hash, raw.query, raw.city, raw.run_id],
        )
        return True

    def iter_raw(self, source: str | None = None, table: str = "raw_responses") -> Iterator[RawResponse]:
        """Raw responses oldest-first, so later fetches overwrite earlier ones on upsert."""
        assert table in RAW_TABLES, table
        sql = f"SELECT id, source, url, fetched_at, status, content_type, body, content_hash, query, city, run_id FROM {table}"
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

    # ---- courses ---------------------------------------------------------------------
    def upsert_courses(self, courses: list[CourseRecord]) -> None:
        """Replace by id, keeping the earliest first_seen_at ever recorded (like postings)."""
        if not courses:
            return
        ids = [c.id for c in courses]
        existing = dict(self.con.execute(
            "SELECT id, first_seen_at FROM courses WHERE id IN (SELECT UNNEST(?))", [ids]).fetchall())
        rows = []
        for c in courses:
            old_first = existing.get(c.id)
            if old_first and c.first_seen_at and old_first < c.first_seen_at:
                c = c.model_copy(update={"first_seen_at": old_first})
            data = c.model_dump(mode="json")
            row = []
            for col in COURSE_DB_COLUMNS:
                if col in COURSE_JSON_COLUMNS:
                    v = data[col]
                    row.append(None if v is None else json.dumps(v, ensure_ascii=False))
                else:
                    row.append(getattr(c, col))
            rows.append(row)
        placeholders = ", ".join("?" for _ in COURSE_DB_COLUMNS)
        self.con.execute("BEGIN")
        try:
            self.con.execute("DELETE FROM courses WHERE id IN (SELECT UNNEST(?))", [ids])
            self.con.executemany(f"INSERT INTO courses ({', '.join(COURSE_DB_COLUMNS)}) VALUES ({placeholders})", rows)
            self.con.execute("COMMIT")
        except Exception:
            self.con.execute("ROLLBACK")
            raise

    def iter_courses(self, source: str | None = None) -> Iterator[CourseRecord]:
        sql = f"SELECT {', '.join(COURSE_DB_COLUMNS)} FROM courses"
        params: list = []
        if source:
            sql += " WHERE source = ?"
            params.append(source)
        for row in self.con.execute(sql + " ORDER BY id", params).fetchall():
            data = dict(zip(COURSE_DB_COLUMNS, row))
            for col in COURSE_JSON_COLUMNS:
                if data[col] is not None:
                    data[col] = json.loads(data[col])
            data["prerequisites"] = data["prerequisites"] or []
            data["notes"] = data["notes"] or ""
            data["verified"] = bool(data["verified"])
            yield CourseRecord(**data)

    def delete_courses(self, source: str | None = None) -> None:
        if source:
            self.con.execute("DELETE FROM courses WHERE source = ?", [source])
        else:
            self.con.execute("DELETE FROM courses")

    # ---- runs ------------------------------------------------------------------------
    def log_run(self, run_id: str, source: str, started_at: datetime, finished_at: datetime, status: str,
                requests: int, raw_new: int, raw_duplicate: int, message: str | None,
                table: str = "source_runs") -> None:
        assert table in ("source_runs", "course_source_runs"), table
        self.con.execute(
            f"INSERT INTO {table} VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [run_id, source, started_at, finished_at, status, requests, raw_new, raw_duplicate, message],
        )
