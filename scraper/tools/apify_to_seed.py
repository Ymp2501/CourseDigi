#!/usr/bin/env python3
"""Turn one Apify run's dataset items into a seed file (coursedigi.apify_jobs.v1) for `import-apify-seed`.

Same rules as the hand-made files of 2026-09-29 .. 10-03 (seed/apify_jobs/MANIFEST.md):
  * Naukri (valig/naukri-jobs-scraper): location = the city when the job URL names it, else "(outside the city)";
    salary_text = salary.label ("Not Disclosed" dropped); posted_at = createdDate (ms) in IST.
  * Indeed (valig/indeed-jobs-scraper): location = the city when the ad's coordinates are within 45 km of the city
    centre, else "<state code> (outside the city)"; salary_text built from baseSalary ("₹15,000 - ₹20,000 a month");
    employment_type = the jobTypes labels; experience_text = "Fresher" when one of them is; URL = viewjob?jk=<key>.
  * Every text value is scrubbed of e-mails / Indian phone numbers; an item whose title or employer contained one is
    dropped (items_dropped_pii). `--drop ID,ID` drops items by hand (e.g. an employer that is a private person's name;
    the script lists likely ones as "check:"), also counted in items_dropped_pii.
Kept per item: source_job_id, title, company, location, salary_text, experience_text, employment_type, posted_at,
job_url. Nothing else (no descriptions, recruiter names, addresses).

Usage (from scraper/):
  python tools/apify_to_seed.py PLAN.json FILE_NAME --run RUN_ID --fetched-at ISO --items RAW.json [--drop ID,ID]
PLAN.json: {"runs": [{"file", "city", "source", "actor", "query", "location", "roles", "filters"}, ...]}.
RAW.json: the get-dataset-items result (an object with "items", or a plain list). Fields to ask for:
  Naukri: id,title,company.name,salary.label,experience.text,employmentType,createdDate,url
  Indeed: key,title,employer.name,location.latitude,location.longitude,location.admin1Code,baseSalary,jobTypes,datePublished
Prints one TSV line for the manifest: file, run, city, board, fetched, kept, est. cost.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from coursedigi_scraper.sources.firecrawl_jobs import has_pii, scrub_pii  # noqa: E402

SEED_DIR = ROOT / "seed" / "apify_jobs"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
PRICE = {"indeed": 0.0001, "naukri": 0.0004}  # USD per result (free tier); + $0.001 per start (256 MB)

# city id -> (name, centre lat, lon, slugs a Naukri URL may use)
CITIES: dict[str, tuple[str, float, float, tuple[str, ...]]] = {
    "jaipur": ("Jaipur", 26.9124, 75.7873, ("jaipur",)),
    "lucknow": ("Lucknow", 26.8467, 80.9462, ("lucknow",)),
    "indore": ("Indore", 22.7196, 75.8577, ("indore",)),
    "bhopal": ("Bhopal", 23.2599, 77.4126, ("bhopal",)),
    "patna": ("Patna", 25.5941, 85.1376, ("patna",)),
    "kanpur": ("Kanpur", 26.4499, 80.3319, ("kanpur",)),
    "delhi": ("Delhi", 28.6139, 77.2090, ("delhi", "new-delhi", "delhi-ncr")),
    "mumbai": ("Mumbai", 19.0760, 72.8777, ("mumbai", "mumbai-all-areas", "mumbai-suburban")),
    "bengaluru": ("Bengaluru", 12.9716, 77.5946, ("bengaluru", "bangalore")),
    "hyderabad": ("Hyderabad", 17.3850, 78.4867, ("hyderabad", "secunderabad")),
    "pune": ("Pune", 18.5204, 73.8567, ("pune",)),
    "ahmedabad": ("Ahmedabad", 23.0225, 72.5714, ("ahmedabad",)),
    "kolkata": ("Kolkata", 22.5726, 88.3639, ("kolkata",)),
    "chennai": ("Chennai", 13.0827, 80.2707, ("chennai",)),
    "nagpur": ("Nagpur", 21.1458, 79.0882, ("nagpur",)),
    "surat": ("Surat", 21.1702, 72.8311, ("surat",)),
    "varanasi": ("Varanasi", 25.3176, 82.9739, ("varanasi",)),
    "ranchi": ("Ranchi", 23.3441, 85.3096, ("ranchi",)),
    "bhubaneswar": ("Bhubaneswar", 20.2961, 85.8245, ("bhubaneswar",)),
    "guwahati": ("Guwahati", 26.1445, 91.7362, ("guwahati",)),
    "agra": ("Agra", 27.1767, 78.0081, ("agra",)),
}
RADIUS_KM = 45
UNITS = {"MONTH": "month", "YEAR": "year", "HOUR": "hour", "DAY": "day", "WEEK": "week"}
COMPANY_WORDS = re.compile(
    r"\b(pvt|private|ltd|limited|llp|inc|corp|company|co|services?|solutions?|technolog\w*|tech|consult\w*|"
    r"enterprises?|industries|group|global|india|international|systems?|infotech|software|academy|institute|school|"
    r"college|university|hospital|clinic|pharma\w*|finance|bank|insurance|placements?|hr|staffing|recruit\w*|"
    r"manpower|agency|associates|traders?|trading|store|mart|retail|logistics|foundation|trust|society|labs?|"
    r"hotel|restaurant|motors?|automobiles?|electricals?|engineering|works|centre|center|organi[sz]ation|bpo|jewel\w*|"
    r"career\w*|talent\w*|hire\w*|hiring|securities|digital|advisor\w*|sphere|opc|the|glp|sbs|exports?|textiles?|"
    r"fashions?|foods?|realty|builders?|properties|media|marketing|ventures?|partners?|world|planet\w*|hub|point)\b", re.I)


def _get(d: dict, dotted: str):
    if dotted in d:
        return d[dotted]
    cur = d
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p = math.pi / 180
    a = math.sin((lat2 - lat1) * p / 2) ** 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(a))


def _naukri(it: dict, city: str) -> dict:
    name, _, _, slugs = CITIES[city]
    url = str(_get(it, "url") or "")
    slug = "-" + url.rsplit("/", 1)[-1].lower() + "-"
    loc = name if any(f"-{s}-" in slug for s in slugs) else "(outside the city)"
    ms = _get(it, "createdDate")
    posted = dt.datetime.fromtimestamp(ms / 1000, IST).isoformat(timespec="seconds") if isinstance(ms, (int, float)) else None
    sal = _get(it, "salary.label")
    return {
        "source_job_id": str(_get(it, "id") or ""), "title": _get(it, "title"), "company": _get(it, "company.name"),
        "location": loc, "salary_text": None if not sal or sal.strip().lower() == "not disclosed" else sal,
        "experience_text": _get(it, "experience.text"), "employment_type": _get(it, "employmentType"),
        "posted_at": posted, "job_url": url,
    }


def _indeed(it: dict, city: str) -> dict:
    name, clat, clon, _ = CITIES[city]
    lat, lon = _get(it, "location.latitude"), _get(it, "location.longitude")
    near = isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and _km(lat, lon, clat, clon) <= RADIUS_KM
    state = _get(it, "location.admin1Code") or ""
    loc = name if near else f"{state} (outside the city)".strip()
    sal = _get(it, "baseSalary") or {}
    salary = None
    if isinstance(sal, dict) and (sal.get("min") or sal.get("max")):
        lo, hi = sal.get("min"), sal.get("max")
        unit = UNITS.get(str(sal.get("unitOfWork") or "").upper(), "")
        amount = f"₹{lo:,.0f} - ₹{hi:,.0f}" if lo and hi and lo != hi else f"₹{(lo or hi):,.0f}"
        salary = f"{amount} a {unit}" if unit else amount
    types = list((_get(it, "jobTypes") or {}).values())
    key = str(_get(it, "key") or "")
    out = {
        "source_job_id": key, "title": _get(it, "title"), "company": _get(it, "employer.name"), "location": loc,
        "salary_text": salary, "experience_text": "Fresher" if "Fresher" in types else None,
        "employment_type": ", ".join(types) or None, "posted_at": _get(it, "datePublished"),
        "job_url": f"https://in.indeed.com/viewjob?jk={key}",
    }
    return out


def maybe_person(company: str | None) -> bool:
    """An employer that looks like a private person's name (2-3 plain words, no business word)."""
    if not company:
        return False
    words = company.replace(".", " ").split()
    return 2 <= len(words) <= 3 and not COMPANY_WORDS.search(company) and all(w[:1].isupper() for w in words if w.isalpha())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("file")
    ap.add_argument("--run", required=True)
    ap.add_argument("--fetched-at", required=True)
    ap.add_argument("--items", required=True)
    ap.add_argument("--drop", default="")
    a = ap.parse_args()

    spec = next((r for r in json.loads(Path(a.plan).read_text())["runs"] if r["file"] == a.file), None)
    if spec is None:
        print(f"no run {a.file!r} in {a.plan}", file=sys.stderr)
        return 2
    raw = json.loads(Path(a.items).read_text())
    items = raw["items"] if isinstance(raw, dict) else raw
    board, city = spec["source"], spec["city"]
    conv = _naukri if board == "naukri" else _indeed
    drop = {x.strip() for x in a.drop.split(",") if x.strip()}
    kept, dropped, seen = [], 0, set()
    for it in items:
        row = conv(it, city)
        if not row["source_job_id"] or row["source_job_id"] in seen:
            continue
        seen.add(row["source_job_id"])
        if row["source_job_id"] in drop or has_pii(row["title"]) or has_pii(row["company"]):
            dropped += 1
            continue
        row = {k: (scrub_pii(v) if isinstance(v, str) and k != "job_url" else v) for k, v in row.items()}
        kept.append({k: v for k, v in row.items() if v not in (None, "")})
    cost = round(PRICE[board] * len(items) + 0.001, 4)
    doc = {
        "format": "coursedigi.apify_jobs.v1", "actor": spec["actor"], "run_id": a.run, "fetched_at": a.fetched_at,
        "city": city, "source": board, "query": spec["query"], "location": spec["location"], "roles": spec["roles"],
        "filters": spec["filters"], "items_fetched": len(items), "items_dropped_pii": dropped, "cost_usd_est": cost,
        "items": kept,
    }
    out = SEED_DIR / a.file
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for r in kept:
        if maybe_person(r.get("company")):
            print(f"check: {r['source_job_id']}\t{r.get('company')}\t{r.get('title')}", file=sys.stderr)
    print(f"{a.file}\t{a.run}\t{city}\t{board}\t{len(items)}\t{len(kept)}\t${cost:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
