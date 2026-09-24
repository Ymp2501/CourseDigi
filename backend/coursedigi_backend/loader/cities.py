"""Load shared/reference/cities.json (ids identical to web/src/api/mock/fixtures/cities.json).

Accepted shapes: {"cities": [...]} or a bare list. Each city:
{id, name: {en, hi}, state: {en, hi}, aliases?: [..], tier?: int}
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from ..models import City
from .common import LoadReport, RowError, bilingual, check_id, file_sha256, record_load, str_list, upsert


def load_cities(session: Session, path: Path) -> LoadReport:
    report = LoadReport("cities", str(path))
    if not path.exists():
        report.missing = True
        return report
    report.sha256 = file_sha256(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        report.warn(f"cannot parse JSON: {e}")
        return report
    items = data.get("cities", []) if isinstance(data, dict) else data if isinstance(data, list) else []
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for i, raw in enumerate(items):
        report.rows_read += 1
        where = f"cities[{i}]"
        try:
            if not isinstance(raw, dict):
                raise RowError("not an object")
            cid = check_id(raw.get("id"), "city id")
            where = f"city {cid}"
            if cid in seen:
                raise RowError("duplicate id")
            n_en, n_hi = bilingual(raw.get("name"), "name")
            s_en, s_hi = bilingual(raw.get("state"), "state")
            aliases = str_list(raw.get("aliases"), "aliases")
            tier = raw.get("tier")
            tier = int(tier) if tier not in (None, "") else None
        except (RowError, ValueError, TypeError) as e:
            report.skip(where, str(e))
            continue
        seen.add(cid)
        rows.append(dict(id=cid, name_en=n_en, name_hi=n_hi, state_en=s_en, state_hi=s_hi, aliases=aliases, tier=tier))
    upsert(session, City, rows)
    report.rows_loaded = len(rows)
    record_load(session, report)
    return report
