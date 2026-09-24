"""Load scraper/exports/skill_demand.csv and role_demand.csv (CONTRACT §4).

An export is a complete snapshot, so by default rows that are no longer in the file are
removed (`prune=True`). Re-loading the same file is a no-op apart from the audit row.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import City, Role, RoleDemand, Skill, SkillDemand
from .common import LoadReport, RowError, delete_missing, file_sha256, opt_date, record_load, upsert

SKILL_COLS = ["city_id", "role_id", "skill_id", "postings_with_skill", "postings_total", "share", "window_start", "window_end"]
ROLE_COLS = ["city_id", "role_id", "postings_total", "window_start", "window_end"]


def _int(v: Any, what: str) -> int:
    try:
        f = float(v)
    except (TypeError, ValueError) as e:
        raise RowError(f"{what} is not a number: {v!r}") from e
    if f < 0 or f != int(f):
        raise RowError(f"{what} must be a non-negative integer: {v!r}")
    return int(f)


def _read_csv(path: Path, report: LoadReport, cols: list[str]) -> list[dict[str, str]] | None:
    if not path.exists():
        report.missing = True
        return None
    report.sha256 = file_sha256(path)
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in cols if c not in (reader.fieldnames or [])]
        if missing:
            report.warn(f"missing columns {missing}; file ignored")
            return None
        return list(reader)


def _refs(session: Session) -> tuple[set[str], set[str], set[str]]:
    return (
        set(session.scalars(select(City.id))),
        set(session.scalars(select(Role.id))),
        set(session.scalars(select(Skill.id))),
    )


def load_skill_demand(session: Session, path: Path, prune: bool = True) -> LoadReport:
    report = LoadReport("skill_demand", str(path))
    data = _read_csv(path, report, SKILL_COLS)
    if data is None:
        return report
    cities, roles, skills = _refs(session)
    rows: dict[tuple[str, str, str], dict[str, Any]] = {}
    for n, raw in enumerate(data, 2):  # line 1 = header
        report.rows_read += 1
        try:
            key = (raw["city_id"].strip(), raw["role_id"].strip(), raw["skill_id"].strip())
            for val, known, what in zip(key, (cities, roles, skills), ("city_id", "role_id", "skill_id")):
                if val not in known:
                    raise RowError(f"unknown {what} {val!r}")
            with_skill = _int(raw["postings_with_skill"], "postings_with_skill")
            total = _int(raw["postings_total"], "postings_total")
            if total == 0 or with_skill > total:
                raise RowError(f"postings_with_skill={with_skill} / postings_total={total} is inconsistent")
            share = float(raw["share"]) if raw.get("share") not in (None, "") else with_skill / total
            if not 0 <= share <= 1:
                raise RowError(f"share {share} outside 0..1")
            ws, we = opt_date(raw["window_start"], "window_start"), opt_date(raw["window_end"], "window_end")
            if ws is None or we is None or ws > we:
                raise RowError("bad window_start/window_end")
        except (RowError, ValueError, KeyError) as e:
            report.skip(f"line {n}", str(e))
            continue
        if key in rows:
            report.warn(f"line {n}: duplicate {key}; last one wins")
        rows[key] = dict(
            city_id=key[0], role_id=key[1], skill_id=key[2], postings_with_skill=with_skill,
            postings_total=total, share=round(share, 4), window_start=ws, window_end=we,
        )
    upsert(session, SkillDemand, list(rows.values()), keys=["city_id", "role_id", "skill_id"])
    if prune:
        report.details["pruned"] = delete_missing(session, SkillDemand, ["city_id", "role_id", "skill_id"], set(rows))
    report.rows_loaded = len(rows)
    record_load(session, report)
    return report


def load_role_demand(session: Session, path: Path, prune: bool = True) -> LoadReport:
    report = LoadReport("role_demand", str(path))
    data = _read_csv(path, report, ROLE_COLS)
    if data is None:
        return report
    cities, roles, _ = _refs(session)
    rows: dict[tuple[str, str], dict[str, Any]] = {}
    for n, raw in enumerate(data, 2):
        report.rows_read += 1
        try:
            key = (raw["city_id"].strip(), raw["role_id"].strip())
            if key[0] not in cities:
                raise RowError(f"unknown city_id {key[0]!r}")
            if key[1] not in roles:
                raise RowError(f"unknown role_id {key[1]!r}")
            total = _int(raw["postings_total"], "postings_total")
            ws, we = opt_date(raw["window_start"], "window_start"), opt_date(raw["window_end"], "window_end")
            if ws is None or we is None or ws > we:
                raise RowError("bad window_start/window_end")
        except (RowError, ValueError, KeyError) as e:
            report.skip(f"line {n}", str(e))
            continue
        rows[key] = dict(city_id=key[0], role_id=key[1], postings_total=total, window_start=ws, window_end=we)
    upsert(session, RoleDemand, list(rows.values()))
    if prune:
        report.details["pruned"] = delete_missing(session, RoleDemand, ["city_id", "role_id"], set(rows))
    report.rows_loaded = len(rows)
    record_load(session, report)
    return report


def load_demand(session: Session, skill_path: Path, role_path: Path, prune: bool = True) -> list[LoadReport]:
    return [load_skill_demand(session, skill_path, prune), load_role_demand(session, role_path, prune)]
