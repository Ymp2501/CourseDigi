"""Microsoft Learn Catalog API (official, public, no key).

    GET https://learn.microsoft.com/api/learn/catalog/?locale=en-us&type=modules,learningPaths
        &level=beginner&product=excel

Documented at https://learn.microsoft.com/training/support/catalog-api-developer-reference.
The API has no free-text search, so targeting uses its own filters: one request per entry in
`filters` (each a dict of product/role/subject params) per locale, always with
`level=beginner`. Every module / learning path is free (Microsoft's policy), so cost is 0.

Shape (as documented; our fixture is hand-made, NOT captured live):
    {"modules": [{"uid", "type": "module", "title", "summary", "duration_in_minutes",
                  "levels": ["beginner"], "roles": [...], "products": [...], "subjects": [...],
                  "locale": "en-us", "url": "https://learn.microsoft.com/en-us/training/modules/x/?WT.mc_id=api_CatalogApi",
                  "number_of_children": 7, ...}],
     "learningPaths": [{... same keys, "modules": [uids] ...}], ...}
Device: modules run in a browser; Microsoft does not state phone vs computer, so `device`
stays null (hands-on labs usually need a computer - left to curation).
"""
from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit

from ..models import RawResponse
from .base import CourseAdapter, CourseFields
from .models import Bilingual, CourseRecord, CourseRequest

API_URL = "https://learn.microsoft.com/api/learn/catalog/"

CREDENTIALS = {
    "module": Bilingual(en="Microsoft Learn badge (module completion)", hi="माइक्रोसॉफ्ट लर्न बैज (मॉड्यूल पूरा करने पर)"),
    "learningPath": Bilingual(en="Microsoft Learn trophy (learning path completion)",
                              hi="माइक्रोसॉफ्ट लर्न ट्रॉफी (लर्निंग पाथ पूरा करने पर)"),
}


def _strip_tracking(url: str) -> str:
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


class MicrosoftLearnAdapter(CourseAdapter):
    name = "microsoft_learn"
    default_provider = "Microsoft Learn"
    expects_json = True
    hosts = ("learn.microsoft.com",)
    fragility = "official documented API; filter slugs (product/role/subject ids) unverified"

    def plan(self) -> list[CourseRequest]:
        locales = self.cfg.get("locales", ["en-us"])
        types = ",".join(self.cfg.get("types", ["modules", "learningPaths"]))
        level = self.cfg.get("level", "beginner")
        reqs = []
        for flt in self.cfg.get("filters", []) or [{}]:
            for loc in locales:
                params = {"locale": loc, "type": types, "level": level, **{k: str(v) for k, v in flt.items()}}
                label = ",".join(f"{k}={v}" for k, v in flt.items()) or "all-beginner"
                reqs.append(CourseRequest(url=API_URL, params=params, query=f"{label};{loc}", kind="search"))
        return reqs

    def parse(self, raw: RawResponse) -> list[CourseRecord]:
        if raw.status != 200:
            return []
        data = self.load_json(raw)
        items = [*(data.get("modules") or []), *(data.get("learningPaths") or [])]

        def extract(item: dict) -> CourseFields | None:
            kind = item.get("type") or ("learningPath" if "modules" in item else "module")
            if kind not in CREDENTIALS:
                return None
            return CourseFields(
                title=item.get("title") or "",
                source_course_id=item.get("uid"),
                url=_strip_tracking(item["url"]) if item.get("url") else None,
                provider="Microsoft Learn",
                description=item.get("summary"),
                is_free=True,
                duration_minutes=item.get("duration_in_minutes"),
                languages=item.get("locale"),
                level=item.get("levels"),
                credential=CREDENTIALS[kind],
                notes=[f"type={kind}"],
            )

        return self.build_many(raw, items, extract)
