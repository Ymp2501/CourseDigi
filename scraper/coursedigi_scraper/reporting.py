"""`stats` and `export` - read-only views over the postings table."""
from __future__ import annotations

from pathlib import Path

from .db import Database

# Columns written by `export` (description included; raw body is not).
EXPORT_COLUMNS = """
    p.id, p.source, p.source_job_id, p.source_url, p.fetched_at, p.first_seen_at, p.posted_at,
    p.title_raw, p.title_normalised, p.company, p.city, p.state, p.locality, p.location_raw, p.remote_flag,
    p.experience_min, p.experience_max, p.experience_raw, p.experience_unknown,
    p.salary_min, p.salary_max, p.salary_period, p.salary_raw, p.education_raw, p.employment_type,
    p.description_text, p.language_detected, p.role_family_guess, p.raw_id, p.raw_hash
"""


def _rows(db: Database, sql: str) -> list[tuple]:
    return db.con.execute(sql).fetchall()


def compute_stats(db: Database) -> dict:
    total = db.count("postings")
    canonical = db.con.execute("SELECT COUNT(*) FROM postings WHERE id = canonical_id").fetchone()[0]
    pct = db.con.execute(
        """
        SELECT
          ROUND(100.0 * AVG(CASE WHEN salary_min IS NOT NULL OR salary_max IS NOT NULL THEN 1 ELSE 0 END), 1),
          ROUND(100.0 * AVG(CASE WHEN salary_raw IS NOT NULL THEN 1 ELSE 0 END), 1),
          ROUND(100.0 * AVG(CASE WHEN NOT experience_unknown THEN 1 ELSE 0 END), 1),
          ROUND(100.0 * AVG(CASE WHEN education_raw IS NOT NULL THEN 1 ELSE 0 END), 1)
        FROM postings WHERE id = canonical_id
        """
    ).fetchone()
    last_run = db.con.execute("SELECT run_id FROM source_runs ORDER BY finished_at DESC LIMIT 1").fetchone()
    runs = []
    if last_run:
        runs = db.con.execute("SELECT source, status, requests, raw_new, raw_duplicate, message FROM source_runs "
                              "WHERE run_id = ? ORDER BY source", [last_run[0]]).fetchall()
    return {
        "raw_responses": db.count("raw_responses"),
        "postings_total": total,
        "postings_canonical": canonical,
        "duplicate_rate_pct": round(100.0 * (total - canonical) / total, 1) if total else 0.0,
        "by_source": _rows(db, "SELECT source, COUNT(*) AS n, SUM(CASE WHEN id = canonical_id THEN 1 ELSE 0 END) "
                               "FROM postings GROUP BY 1 ORDER BY 2 DESC"),
        "by_city": _rows(db, "SELECT COALESCE(city, CASE WHEN remote_flag THEN '(remote)' ELSE '(none)' END), COUNT(*) "
                             "FROM postings WHERE id = canonical_id GROUP BY 1 ORDER BY 2 DESC"),
        "by_role_family": _rows(db, "SELECT COALESCE(role_family_guess, '(none)'), COUNT(*) FROM postings "
                                    "WHERE id = canonical_id GROUP BY 1 ORDER BY 2 DESC"),
        "by_language": _rows(db, "SELECT COALESCE(language_detected, '(none)'), COUNT(*) FROM postings "
                                 "WHERE id = canonical_id GROUP BY 1 ORDER BY 2 DESC"),
        "pct_salary_parsed": pct[0] or 0.0,
        "pct_salary_raw": pct[1] or 0.0,
        "pct_experience": pct[2] or 0.0,
        "pct_education": pct[3] or 0.0,
        "last_run": {"run_id": last_run[0] if last_run else None, "sources": runs},
    }


def export(db: Database, out_dir: str | Path) -> tuple[Path, Path, int]:
    """Write deduplicated (canonical) postings, with a duplicate_count column, to CSV and Parquet."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    csv_path, pq_path = out / "postings.csv", out / "postings.parquet"
    query = f"""
        SELECT {EXPORT_COLUMNS},
               (SELECT COUNT(*) - 1 FROM postings d WHERE d.canonical_id = p.id) AS duplicate_count,
               (SELECT STRING_AGG(DISTINCT d.source, ',' ORDER BY d.source) FROM postings d WHERE d.canonical_id = p.id) AS seen_on_sources
        FROM postings p
        WHERE p.id = p.canonical_id
        ORDER BY p.city, p.role_family_guess, p.first_seen_at, p.id
    """
    # Paths are ours (not user SQL) - single quotes escaped defensively.
    db.con.execute(f"COPY ({query}) TO '{str(csv_path).replace(chr(39), chr(39) * 2)}' (HEADER, DELIMITER ',')")
    db.con.execute(f"COPY ({query}) TO '{str(pq_path).replace(chr(39), chr(39) * 2)}' (FORMAT PARQUET)")
    n = db.con.execute("SELECT COUNT(*) FROM postings WHERE id = canonical_id").fetchone()[0]
    return csv_path, pq_path, n
