"""Shared loader helpers: reports, dialect-aware upserts, audit rows, parsing utilities."""
from __future__ import annotations

import datetime as dt
import hashlib
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import delete, select, tuple_
from sqlalchemy.orm import Session

from ..models import Base, DataLoad

log = logging.getLogger("coursedigi.loader")

ID_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")


class RowError(ValueError):
    """A single bad input row. The loader logs it and moves on."""


@dataclass
class LoadReport:
    kind: str
    source_file: str
    sha256: str = ""
    rows_read: int = 0
    rows_loaded: int = 0
    rows_skipped: int = 0
    warnings: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)
    missing: bool = False

    def skip(self, where: str, why: str) -> None:
        self.rows_skipped += 1
        msg = f"skipped {where}: {why}"
        self.warnings.append(msg)
        log.warning("[%s] %s", self.kind, msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)
        log.warning("[%s] %s", self.kind, msg)

    def summary(self) -> str:
        if self.missing:
            return f"{self.kind:<16} {self.source_file}: not found (skipped)"
        extra = "".join(f", {k}={v}" for k, v in self.details.items() if isinstance(v, (int, str)) and k != "version")
        return (
            f"{self.kind:<16} read={self.rows_read} loaded={self.rows_loaded} skipped={self.rows_skipped} "
            f"warnings={len(self.warnings)}{extra}  <- {self.source_file}"
        )


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def record_load(session: Session, report: LoadReport) -> None:
    details = dict(report.details)
    if report.warnings:
        details["warnings"] = report.warnings[:200]
        details["warnings_total"] = len(report.warnings)
    session.add(
        DataLoad(
            kind=report.kind,
            source_file=report.source_file[-1024:],
            sha256=report.sha256,
            rows_read=report.rows_read,
            rows_loaded=report.rows_loaded,
            rows_skipped=report.rows_skipped,
            details=details or None,
        )
    )


# ------------------------------------------------------------------ upsert


def upsert(session: Session, model: type[Base], rows: Sequence[dict[str, Any]], keys: Sequence[str] | None = None) -> None:
    """Insert-or-update rows (all dicts must have the same keys).

    MySQL: INSERT ... ON DUPLICATE KEY UPDATE; SQLite/PostgreSQL: INSERT ... ON CONFLICT DO UPDATE;
    anything else: ORM merge.
    """
    if not rows:
        return
    table = model.__table__
    keys = list(keys or [c.name for c in table.primary_key.columns])
    cols = list(rows[0].keys())
    update_cols = [c for c in cols if c not in keys]
    dialect = session.get_bind().dialect.name
    if dialect == "mysql":
        from sqlalchemy.dialects.mysql import insert as my_insert

        stmt = my_insert(table)
        if update_cols:
            stmt = stmt.on_duplicate_key_update({c: stmt.inserted[c] for c in update_cols})
        else:
            stmt = stmt.prefix_with("IGNORE")
    elif dialect in ("sqlite", "postgresql"):
        if dialect == "sqlite":
            from sqlalchemy.dialects.sqlite import insert as dialect_insert
        else:
            from sqlalchemy.dialects.postgresql import insert as dialect_insert  # type: ignore[no-redef]
        stmt = dialect_insert(table)
        if update_cols:
            stmt = stmt.on_conflict_do_update(index_elements=keys, set_={c: stmt.excluded[c] for c in update_cols})
        else:
            stmt = stmt.on_conflict_do_nothing(index_elements=keys)
    else:  # pragma: no cover - portability fallback
        for r in rows:
            session.merge(model(**r))
        return
    for chunk in _chunks(rows, 500):
        session.execute(stmt, chunk)


def replace_children(session: Session, model: type[Base], parent_col: str, parent_ids: Iterable[str], rows: list[dict[str, Any]]) -> None:
    """Delete all child rows of the given parents, then insert `rows` (link-table replace)."""
    ids = list(parent_ids)
    col = getattr(model, parent_col)
    for chunk in _chunks(ids, 500):
        session.execute(delete(model).where(col.in_(chunk)))
    for chunk in _chunks(rows, 500):
        session.execute(model.__table__.insert(), chunk)


def delete_missing(session: Session, model: type[Base], key_cols: Sequence[str], keep: set[tuple]) -> int:
    """Delete rows whose key tuple is not in `keep`. Returns number deleted."""
    cols = [getattr(model, c) for c in key_cols]
    existing = {tuple(r) for r in session.execute(select(*cols)).all()}
    gone = list(existing - keep)
    for chunk in _chunks(gone, 300):
        if len(cols) == 1:
            session.execute(delete(model).where(cols[0].in_([g[0] for g in chunk])))
        else:
            session.execute(delete(model).where(tuple_(*cols).in_(chunk)))
    return len(gone)


def _chunks(seq: Sequence[Any], n: int) -> Iterable[Sequence[Any]]:
    for i in range(0, len(seq), n):
        yield seq[i : i + n]


# ------------------------------------------------------------------ parsing helpers


def check_id(value: Any, what: str = "id") -> str:
    if not isinstance(value, str) or not ID_RE.match(value):
        raise RowError(f"invalid {what} {value!r} (must be lowercase snake_case ASCII)")
    return value


def bilingual(value: Any, what: str, required: bool = True) -> tuple[str | None, str | None]:
    """{en, hi} -> (en, hi). A plain string is used for both. hi falls back to en."""
    if value is None or value == "" or value == {}:
        if required:
            raise RowError(f"missing {what}")
        return None, None
    if isinstance(value, str):
        return value.strip(), value.strip()
    if isinstance(value, dict):
        en = value.get("en")
        hi = value.get("hi")
        en = en.strip() if isinstance(en, str) and en.strip() else None
        hi = hi.strip() if isinstance(hi, str) and hi.strip() else None
        if en is None and hi is None:
            if required:
                raise RowError(f"empty {what}")
            return None, None
        return (en or hi), (hi or en)
    raise RowError(f"{what} must be {{en, hi}} or a string, got {type(value).__name__}")


def str_list(value: Any, what: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if not isinstance(value, (list, tuple)):
        raise RowError(f"{what} must be a list")
    return [str(v) for v in value if v is not None and str(v) != ""]


def opt_int(value: Any, what: str) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise RowError(f"{what} must be a number")
    try:
        f = float(value)
    except (TypeError, ValueError) as e:
        raise RowError(f"{what} must be a number, got {value!r}") from e
    if f < 0:
        raise RowError(f"{what} must be >= 0")
    return int(round(f))


def opt_float(value: Any, what: str) -> float | None:
    if value is None or value == "":
        return None
    try:
        f = float(value)
    except (TypeError, ValueError) as e:
        raise RowError(f"{what} must be a number, got {value!r}") from e
    if f < 0:
        raise RowError(f"{what} must be >= 0")
    return f


def opt_date(value: Any, what: str) -> dt.date | None:
    if value is None or value == "":
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    try:
        return dt.date.fromisoformat(str(value)[:10])
    except ValueError as e:
        raise RowError(f"{what} is not an ISO date: {value!r}") from e


def opt_datetime(value: Any) -> dt.datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, dt.datetime):
        return value.replace(tzinfo=None)
    try:
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


_TRACKING = re.compile(r"^(utm_\w+|gclid|fbclid|ref|source)$", re.I)


def normalize_url(url: str) -> str:
    """Normalise a course URL for de-duplication (scheme/host case, www., default port,
    trailing slash and tracking parameters removed, query sorted). The #fragment is KEPT:
    curated courses that share one catalogue page are told apart by `#<course_id>`."""
    url = (url or "").strip()
    if not url:
        return ""
    parts = urlsplit(url if "://" in url else "https://" + url)
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    port = parts.port
    netloc = host if port in (None, 80, 443) else f"{host}:{port}"
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    if len(path) > 1:
        path = path.rstrip("/")
    query = urlencode(sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not _TRACKING.match(k)))
    return urlunsplit(("https", netloc, path, query, parts.fragment))


def url_hash(url: str) -> str:
    return hashlib.sha256(normalize_url(url).encode("utf-8")).hexdigest()
