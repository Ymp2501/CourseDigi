"""Generic schema.org JobPosting (JSON-LD) adapter for company career pages.

Many career sites (and several job boards) embed
    <script type="application/ld+json">{"@type": "JobPosting", ...}</script>
because Google for Jobs asks for it. This adapter fetches the configured pages, optionally
follows links to individual job pages, and extracts every JobPosting object it finds.
The extraction helpers here are reused by other adapters as a fallback.
"""
from __future__ import annotations

import json
import re
from typing import Any, Iterator
from urllib.parse import urljoin, urlsplit

from selectolax.parser import HTMLParser

from .. import parsing as P
from ..logging_setup import get_logger
from ..models import JobPosting, RawResponse
from .base import PostingFields, SourceAdapter

log = get_logger(__name__)


def _walk(obj: Any) -> Iterator[dict]:
    """Yield every dict inside JSON-LD (handles lists and @graph)."""
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            if isinstance(v, (dict, list)):
                yield from _walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v)


def _is_jobposting(d: dict) -> bool:
    t = d.get("@type")
    types = t if isinstance(t, list) else [t]
    return any(isinstance(x, str) and x.lower() == "jobposting" for x in types)


def extract_jobpostings(html: str) -> list[dict]:
    """All JobPosting objects from every JSON-LD block in an HTML page."""
    tree = HTMLParser(html)
    found: list[dict] = []
    for node in tree.css('script[type="application/ld+json"]'):
        text = (node.text() or "").strip()
        if not text:
            continue
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            # Some sites put raw newlines/control characters inside strings.
            try:
                data = json.loads(re.sub(r"[\x00-\x1f]+", " ", text))
            except json.JSONDecodeError:
                log.debug("bad_jsonld_block")
                continue
        found.extend(d for d in _walk(data) if _is_jobposting(d))
    return found


def _text(v: Any) -> str | None:
    if v is None:
        return None
    if isinstance(v, dict):
        return _text(v.get("name") or v.get("value") or v.get("@value"))
    if isinstance(v, list):
        parts = [_text(x) for x in v]
        return ", ".join(p for p in parts if p) or None
    s = str(v).strip()
    return s or None


def _locations(job: dict) -> list[str]:
    locs = job.get("jobLocation") or []
    if isinstance(locs, dict):
        locs = [locs]
    out = []
    for loc in locs:
        if isinstance(loc, str):
            out.append(loc)
            continue
        addr = loc.get("address", loc) if isinstance(loc, dict) else {}
        if isinstance(addr, str):
            out.append(addr)
            continue
        parts = [addr.get("streetAddress"), addr.get("addressLocality"), _text(addr.get("addressRegion")),
                 _text(addr.get("addressCountry"))]
        joined = ", ".join(p for p in parts if p)
        if joined:
            out.append(joined)
    return out


def _salary(job: dict) -> tuple[P.SalaryParse | None, str | None]:
    bs = job.get("baseSalary") or job.get("estimatedSalary")
    if isinstance(bs, list):
        bs = bs[0] if len(bs) == 1 else None
    if not bs:
        return None, None
    if isinstance(bs, (str, int, float)):
        return None, str(bs)
    currency = bs.get("currency") or bs.get("salaryCurrency") or job.get("salaryCurrency")
    value = bs.get("value", {})
    if isinstance(value, (int, float, str)):
        lo = hi = value
        unit = bs.get("unitText")
    else:
        lo = value.get("minValue", value.get("value"))
        hi = value.get("maxValue", value.get("value"))
        unit = value.get("unitText") or bs.get("unitText")
    parsed = P.salary_from_structured(lo, hi, unit, currency)
    return parsed, parsed.raw


def _experience(job: dict) -> tuple[str | None, bool]:
    exp = job.get("experienceRequirements")
    if isinstance(exp, dict):
        months = exp.get("monthsOfExperience")
        if months is not None:
            return f"{months} months", True
        return _text(exp.get("description")), False
    return _text(exp), False


def _education(job: dict) -> str | None:
    edu = job.get("educationRequirements")
    if isinstance(edu, dict):
        return _text(edu.get("credentialCategory") or edu.get("description") or edu.get("name"))
    if isinstance(edu, list):
        return ", ".join(filter(None, (_education({"educationRequirements": e}) for e in edu))) or None
    return _text(edu)


def jsonld_to_fields(job: dict, page_url: str, default_company: str | None = None) -> PostingFields:
    salary, salary_raw = _salary(job)
    exp_raw, exp_is_field = _experience(job)
    ident = job.get("identifier")
    ident = _text(ident.get("value") if isinstance(ident, dict) else ident)
    loc_type = str(job.get("jobLocationType") or "").upper()
    emp = job.get("employmentType")
    return PostingFields(
        title=_text(job.get("title")) or "",
        source_job_id=ident,
        source_url=_text(job.get("url")) or page_url,
        company=_text(job.get("hiringOrganization")) or default_company,
        locations=_locations(job) + ([_text(job.get("applicantLocationRequirements"))] if loc_type == "TELECOMMUTE" else []),
        description=_text(job.get("description")),
        posted_at=job.get("datePosted"),
        salary_raw=salary_raw,
        salary=salary,
        experience_raw=exp_raw,
        experience_is_field=exp_is_field,
        education_raw=_education(job),
        employment_type=", ".join(emp) if isinstance(emp, list) else emp,
        remote=True if loc_type == "TELECOMMUTE" else None,
    )


class SchemaOrgAdapter(SourceAdapter):
    name = "schema_org"

    def _pages(self) -> list[dict]:
        return list(self.cfg.get("pages", []) or [])

    def _company_for(self, url: str) -> str | None:
        for page in self._pages():
            if urlsplit(page["url"]).netloc == urlsplit(url).netloc:
                return page.get("company")
        return None

    def plan(self):
        return [(p["url"], None) for p in self._pages()]  # one plan item per configured page

    def search(self, query, city) -> Iterator[RawResponse]:
        page = next(p for p in self._pages() if p["url"] == query)
        max_links = int(self.cfg.get("max_links_per_page", 30))
        raw = self.fetch(page["url"])
        if raw is None:
            return
        yield raw
        pattern = page.get("follow_links_matching")
        if not pattern or raw.status != 200:
            return
        host = urlsplit(page["url"]).netloc
        seen: set[str] = set()
        for a in HTMLParser(raw.body).css("a[href]"):
            link = urljoin(page["url"], a.attributes.get("href") or "")
            if urlsplit(link).netloc != host or not re.search(pattern, link) or link in seen:
                continue
            seen.add(link)
            if len(seen) > max_links:
                break
            detail = self.fetch(link)
            if detail is not None:
                yield detail

    def parse(self, raw: RawResponse) -> list[JobPosting]:
        if raw.status != 200:
            return []
        company = self._company_for(raw.url)
        return self.build_many(raw, extract_jobpostings(raw.body), lambda j: jsonld_to_fields(j, raw.url, company))
