"""Near-duplicate detection across sources.

1. Blocking: postings are grouped by (normalised title, normalised company, city).
   Only postings in the same block are compared, which keeps this fast.
2. Similarity: token 3-shingle Jaccard similarity of the description texts.
   Two postings in a block are duplicates if similarity >= `similarity_threshold`,
   or if BOTH have no usable description (title+company+city is then all we know).
3. Canonical choice: inside a block, postings are visited "richest first":
   most filled-in key fields, then earliest first_seen_at, then id. Each posting joins the
   first earlier canonical it matches, otherwise it becomes a canonical itself.
   Every posting's `canonical_id` points at its canonical (itself if canonical).
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime

from .db import Database
from .logging_setup import get_logger

log = get_logger(__name__)

_COMPANY_SUFFIX = re.compile(
    r"\b(private|pvt|limited|ltd|llp|inc|incorporated|corp|corporation|company|co|india|technologies|technology|solutions|services)\b\.?"
)
_TOKEN_SPLIT = re.compile(r"[\s.,;:!?()\[\]{}\"'|/\\\-–—•·*_<>=+#&%@]+")
_RICH_FIELDS = ("company", "city", "posted_at", "experience_min", "experience_max", "salary_min", "salary_max",
                "education_raw", "employment_type", "description_text", "source_url")


def normalise_company(name: str | None) -> str:
    if not name:
        return ""
    s = _COMPANY_SUFFIX.sub(" ", name.lower())
    return re.sub(r"[^\wऀ-ॿ]+", "", s)


def tokens(text: str | None) -> list[str]:
    """Lower-case tokens; the splitter is punctuation/whitespace based so Devanagari words
    (whose vowel signs are not 'word characters' for `\\w`) stay whole."""
    if not text:
        return []
    return [t for t in _TOKEN_SPLIT.split(text.lower()) if t]


def shingles(text: str | None, k: int = 3) -> set[tuple[str, ...]]:
    toks = tokens(text)
    if len(toks) < k:
        return {tuple(toks)} if toks else set()
    return {tuple(toks[i : i + k]) for i in range(len(toks) - k + 1)}


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _richness(row: dict) -> int:
    return sum(1 for f in _RICH_FIELDS if row.get(f) not in (None, ""))


def assign_canonicals(rows: list[dict], threshold: float = 0.6, k: int = 3) -> dict[str, str]:
    """Pure function: rows (dicts from the postings table) -> {id: canonical_id}."""
    blocks: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        key = ((r.get("title_normalised") or r.get("title_raw") or "").lower(), normalise_company(r.get("company")),
               (r.get("city") or "").lower())
        blocks[key].append(r)

    result: dict[str, str] = {}
    for members in blocks.values():
        members.sort(key=lambda r: (-_richness(r), r.get("first_seen_at") or datetime.max, r["id"]))
        canon: list[tuple[str, set]] = []
        for r in members:
            sh = shingles(r.get("description_text"), k)
            match = None
            for cid, csh in canon:
                both_empty = not sh and not csh
                if both_empty or jaccard(sh, csh) >= threshold:
                    match = cid
                    break
            if match is None:
                canon.append((r["id"], sh))
                result[r["id"]] = r["id"]
            else:
                result[r["id"]] = match
    return result


def run_dedupe(db: Database, threshold: float = 0.6, k: int = 3) -> dict:
    cur = db.con.execute(
        "SELECT id, title_normalised, title_raw, company, city, first_seen_at, description_text, "
        + ", ".join(f for f in _RICH_FIELDS if f not in ("company", "city", "description_text"))
        + " FROM postings"
    )
    cols = [d[0] for d in cur.description]
    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    mapping = assign_canonicals(rows, threshold, k)
    if mapping:
        db.con.execute("CREATE OR REPLACE TEMP TABLE _canon (id VARCHAR, canonical_id VARCHAR)")
        db.con.executemany("INSERT INTO _canon VALUES (?, ?)", list(mapping.items()))
        db.con.execute("UPDATE postings SET canonical_id = c.canonical_id FROM _canon c WHERE postings.id = c.id")
        db.con.execute("DROP TABLE _canon")
    dups = sum(1 for i, c in mapping.items() if i != c)
    summary = {"postings": len(mapping), "duplicates": dups, "canonical": len(mapping) - dups}
    log.info("dedupe_done", extra=summary)
    return summary
