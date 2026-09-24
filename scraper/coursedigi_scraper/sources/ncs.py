"""National Career Service (ncs.gov.in) - BEST-EFFORT public listing parser.

FRAGILE: the NCS job search is an ASP.NET/SharePoint app. Much of it is rendered with
JavaScript, pagination uses postbacks, and job details / employer contacts need a login.
This adapter therefore:
  1. fetches the configured `search_url` (with {query}, {city} and optional {page}),
  2. extracts any schema.org JobPosting JSON-LD, and otherwise
  3. reads job "cards" from the HTML using CSS selectors that can be overridden in config
     (`sources.ncs.selectors`) when the markup changes.
If NCS serves only a JS shell, you will get raw responses but zero postings - check
`stats` after a run and update the selectors / URL.
"""
from __future__ import annotations

from typing import Iterator
from urllib.parse import quote_plus, urljoin

from selectolax.parser import HTMLParser, Node

from ..models import JobPosting, RawResponse
from .base import PostingFields, SourceAdapter
from .schema_org import extract_jobpostings, jsonld_to_fields

DEFAULT_SELECTORS = {
    "card": "div.job-card, div.jobs-list-item, li.job-listing, tr.job-row",
    "title": ".job-title, h3 a, h3, td.title",
    "link": ".job-title a, h3 a, a.job-link",
    "company": ".company-name, .employer, td.company",
    "location": ".job-location, .location, td.location",
    "experience": ".experience, .exp, td.experience",
    "salary": ".salary, .wage, td.salary",
    "qualification": ".qualification, .education, td.qualification",
    "posted": ".posted-date, .date, td.posted",
    "job_id": "",  # attribute data-job-id on the card is used when present
}


def _first_text(card: Node, selector: str) -> str | None:
    if not selector:
        return None
    node = card.css_first(selector)
    text = node.text(separator=" ", strip=True) if node else None
    return text or None


class NcsAdapter(SourceAdapter):
    name = "ncs"
    query_based = True

    @property
    def selectors(self) -> dict[str, str]:
        return {**DEFAULT_SELECTORS, **(self.cfg.get("selectors") or {})}

    def search(self, query, city) -> Iterator[RawResponse]:
        template = self.cfg.get("search_url")
        if not template:
            return
        pages = int(self.cfg.get("max_pages", 1))
        for page in range(1, pages + 1):
            if page > 1 and "{page}" not in template:
                break
            url = template.format(query=quote_plus(query or ""), city=quote_plus(city or ""), page=page)
            raw = self.fetch(url, query=query, city=city)
            if raw is None:
                return
            yield raw
            if raw.status != 200:
                return

    def parse(self, raw: RawResponse) -> list[JobPosting]:
        if raw.status != 200:
            return []
        jsonld = extract_jobpostings(raw.body)
        if jsonld:
            return self.build_many(raw, jsonld, lambda j: jsonld_to_fields(j, raw.url))
        sel = self.selectors
        cards = HTMLParser(raw.body).css(sel["card"])

        def extract(card: Node) -> PostingFields | None:
            title = _first_text(card, sel["title"])
            if not title:
                return None
            link_node = card.css_first(sel["link"]) if sel["link"] else None
            href = link_node.attributes.get("href") if link_node else None
            location = _first_text(card, sel["location"])
            return PostingFields(
                title=title,
                source_job_id=card.attributes.get("data-job-id") or _first_text(card, sel["job_id"]),
                source_url=urljoin(raw.url, href) if href else None,
                company=_first_text(card, sel["company"]),
                # NCS search is per city; if the card lacks a location we fall back to the searched city.
                locations=[x for x in (location, raw.city) if x],
                description=card.html,
                posted_at=_first_text(card, sel["posted"]),
                salary_raw=_first_text(card, sel["salary"]),
                experience_raw=_first_text(card, sel["experience"]),
                experience_is_field=True,
                education_raw=_first_text(card, sel["qualification"]),
            )

        return self.build_many(raw, cards, extract)
