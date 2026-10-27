#!/usr/bin/env python3
"""Write one Parallel web-search seed file (seed/parallel_jobs/, source `parallel_jobs`) from a small cards file.

Used by the `web-job-collector` subagent (.claude/agents/web-job-collector.md). The collector runs one
web_search per role group x city, copies the job cards it can read in the result excerpts into a cards file,
and this script turns that into a `coursedigi.firecrawl_jobs.v1` file with an `extracted` block (see
seed/parallel_jobs/MANIFEST.md and sources/parallel_jobs.py).

Cards file (JSON):
  {"city": "agra", "role_hint": "telecaller", "objective": "...", "search_queries": ["...", ...],
   "search_id": "search_...", "fetched_at": "2026-10-27T10:00:00Z",
   "results": [{"url": "...", "title": "...", "publish_date": "2026-10-21" | null}, ...],
   "postings": [{"title", "company", "location", "salary_text", "experience_text", "employment_type",
                 "posted_text", "job_url", "source_domain"}, ...],
   "portal_counts": [{"domain", "count", "text", "role_id"}, ...],      (optional)
   "checks": "one line: what was skipped and why"}

Only the result URL / title / date are stored as `response` (no excerpts): with `extracted`, the importer
builds postings from the cards alone, and leaving the excerpts out keeps contact details out of the repo.
Checks: required keys, job_url = a result URL + "#n", location names the city (warning otherwise), no
e-mail / phone number in any text field (error). Prints the file written and a one-line summary.

Usage (from scraper/): python tools/parallel_to_seed.py CARDS.json [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED_DIR = ROOT / "seed" / "parallel_jobs"
KEYS = ("title", "company", "location", "experience_text", "salary_text", "education_text", "skills_listed",
        "employment_type", "posted_text", "job_url", "snippet", "source_domain")
PII = re.compile(r"[\w.+-]+@[\w-]+\.\w{2,}|(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)|(?<!\d)1800[\s-]?\d{3}[\s-]?\d{4}")


def next_number() -> int:
    nums = [int(p.name[:4]) for p in SEED_DIR.glob("[0-9][0-9][0-9][0-9]_*.json")]
    return max(nums, default=0) + 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cards")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    c = json.loads(Path(a.cards).read_text(encoding="utf-8"))
    errors, warnings = [], []
    for k in ("city", "role_hint", "objective", "search_queries", "search_id", "fetched_at", "results", "postings"):
        if k not in c:
            errors.append(f"missing key {k!r}")
    if errors:
        print("\n".join("ERROR " + e for e in errors), file=sys.stderr)
        return 1
    city = c["city"].lower()
    urls = {r["url"] for r in c["results"]}
    postings = []
    for i, p in enumerate(c["postings"]):
        card = {k: p.get(k, [] if k == "skills_listed" else "") for k in KEYS}
        if not card["title"]:
            errors.append(f"card {i}: no title")
        base = card["job_url"].split("#", 1)[0]
        if base not in urls:
            errors.append(f"card {i}: job_url {card['job_url']!r} is not one of the result URLs")
        if not card["source_domain"]:
            card["source_domain"] = re.sub(r"^www\.", "", base.split("/")[2]) if "://" in base else ""
        if city not in (card["location"] or "").lower():
            warnings.append(f"card {i}: location {card['location']!r} does not name {city}")
        for k, v in card.items():
            if k != "job_url" and isinstance(v, str) and PII.search(v):
                errors.append(f"card {i}: personal data in {k}")
        postings.append(card)
    for w in warnings:
        print("WARN " + w, file=sys.stderr)
    if errors:
        print("\n".join("ERROR " + e for e in errors), file=sys.stderr)
        return 1
    doc = {
        "format": "coursedigi.firecrawl_jobs.v1", "tool": "parallel_web_search", "fetched_at": c["fetched_at"],
        "city": city, "role_hint": c["role_hint"], "query": " | ".join(c["search_queries"]), "page_url": None,
        "request": {"objective": c["objective"], "search_queries": c["search_queries"]},
        "response": {"search_id": c["search_id"],
                     "results": [{"url": r["url"], "title": r.get("title"), "publish_date": r.get("publish_date")}
                                 for r in c["results"]]},
        "extracted": {"postings": postings, "portal_counts": c.get("portal_counts", [])},
        "checks": c.get("checks", f"{len(c['results'])} results; {len(postings)} postings copied from excerpts"),
    }
    out = SEED_DIR / f"{next_number():04d}_{city}_{re.sub(r'[^a-z0-9]+', '-', c['role_hint'].lower())}.json"
    if not a.dry_run:
        out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{'(dry run) ' if a.dry_run else ''}{out.name}\t{city}\t{c['role_hint']}\tresults={len(c['results'])}\tpostings={len(postings)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
