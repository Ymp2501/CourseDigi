"""Indian government course portals: SWAYAM, NPTEL, Skill India Digital Hub, NIELIT.

All four are BEST-EFFORT listing-page adapters (see extract.ListingCourseAdapter): they try
schema.org Course JSON-LD first, then embedded JSON, then CSS cards. None of the URLs,
selectors or JSON keys below could be checked against the live sites (the build sandbox
cannot reach them) - they are educated guesses based on how these sites were built, and
every one can be overridden in config.yaml (`search_url`, `pages`, `selectors`).

Fragility:
  * SWAYAM (swayam.gov.in) and NPTEL (nptel.ac.in) are Angular/Svelte apps: the search
    page may be a JavaScript shell with no course data in the HTML. Then `collect` stores
    the response and `parse` yields 0 courses - check `courses stats`.
  * Skill India Digital Hub is a Next.js app; data (if server-rendered) sits in __NEXT_DATA__.
  * NIELIT publishes course lists as plain HTML tables per centre; these are the most
    likely to parse, but the page URL differs per centre.
"""
from __future__ import annotations

import re

from ..models import RawResponse
from .base import CourseFields
from .extract import CardSpec, EmbeddedSpec, ListingCourseAdapter
from .normalise import NOTE_FREE_EXAM_FEE


class SwayamAdapter(ListingCourseAdapter):
    name = "swayam"
    default_provider = "SWAYAM"
    hosts = ("swayam.gov.in",)
    # SWAYAM: "learning is free; a fee is charged for the optional proctored certificate exam".
    free_platform_note = NOTE_FREE_EXAM_FEE
    default_search_url = "https://swayam.gov.in/explorer?searchText={query}"
    card_spec = CardSpec(
        card="div.course-card, div.courseCard",
        title=".course-title, h4",
        link="a[href]",
        provider=".course-institute, .courseInstitute",
        duration=".course-duration, .courseDuration",
        language=".course-language, .courseLanguage",
        level=".course-level",
    )
    fragility = "Angular app; HTML may be a JS shell (then 0 courses)"

    def enrich(self, f: CourseFields, raw: RawResponse) -> None:
        # Course URLs look like https://onlinecourses.swayam2.ac.in/cec24_cs01/preview
        m = re.search(r"/([a-z0-9]+_[a-z0-9]+)/preview", f.url or "", re.I)
        if m:
            f.source_course_id = m.group(1)
        if f.provider and "swayam" not in f.provider.lower():
            f.provider = f"SWAYAM ({f.provider})"


class NptelAdapter(ListingCourseAdapter):
    name = "nptel"
    default_provider = "NPTEL"
    hosts = ("nptel.ac.in",)
    free_platform_note = NOTE_FREE_EXAM_FEE  # NPTEL: free to learn, exam fee for the certificate
    default_search_url = "https://nptel.ac.in/courses?searchText={query}"
    card_spec = CardSpec(
        card="div.course-card, a.course-card",
        title=".course-title, h3",
        link="a[href]",
        provider=".course-institute, .institute",
        duration=".course-duration, .duration",
        language=".course-language, .language",
    )
    fragility = "JS-rendered listing; HTML may hold no cards (then 0 courses)"

    def enrich(self, f: CourseFields, raw: RawResponse) -> None:
        m = re.search(r"/courses/(\d{6,})", f.url or "")
        if m:
            f.source_course_id = m.group(1)
        inst = f.provider
        f.provider = f"NPTEL ({inst})" if inst and "nptel" not in inst.lower() else (inst or "NPTEL")


class SkillIndiaDigitalAdapter(ListingCourseAdapter):
    name = "skill_india_digital"
    default_provider = "Skill India Digital Hub"
    hosts = ("www.skillindiadigital.gov.in",)
    default_search_url = "https://www.skillindiadigital.gov.in/courses?searchText={query}"
    embedded_spec = EmbeddedSpec(
        title=("courseName", "title"),
        url=("courseUrl",),
        slug=("courseId",),
        id=("courseId",),
        provider=("trainingPartnerName", "providerName"),
        description=("courseDescription", "shortDescription"),
        price=("courseFee", "fee"),
        currency=("currency",),
        free=("isFree",),
        duration=("duration", "courseDuration"),
        languages=("languages", "courseLanguages", "language"),
        level=("level", "courseLevel"),
        require_any=("courseId",),
        url_prefix="https://www.skillindiadigital.gov.in/courses/detail/",
    )
    card_spec = CardSpec(card="div.course-card", title=".course-title, h3", link="a[href]",
                         provider=".partner-name", duration=".duration", price=".price", language=".language")
    fragility = "Next.js app; course data only if server-rendered into __NEXT_DATA__; some courses need login"

    def enrich(self, f: CourseFields, raw: RawResponse) -> None:
        if f.provider and "skill india" not in f.provider.lower():
            f.provider = f"Skill India Digital Hub ({f.provider})"


class NielitAdapter(ListingCourseAdapter):
    name = "nielit"
    default_provider = "NIELIT"
    hosts = ("www.nielit.gov.in",)
    default_search_url = None  # no site search; configure centre course-list pages instead
    default_pages = ("https://www.nielit.gov.in/content/short-term-courses",)
    card_spec = CardSpec(
        card="table.course-list tr, table.views-table tbody tr",
        title="td:nth-child(2)",
        link="a[href]",
        duration="td:nth-child(3)",
        price="td:nth-child(4)",
        language="td.language",
    )
    fragility = "plain HTML tables per centre; URL and column order differ between centres"

    def enrich(self, f: CourseFields, raw: RawResponse) -> None:
        f.provider = f.provider or "NIELIT"
        m = re.search(r"/content/([a-z0-9-]+)/?$", f.url or "")
        if m and f.url != raw.url:
            f.source_course_id = m.group(1)
        if f.url is None or f.url == raw.url:
            # Table rows without a link: identify by title within this page.
            f.source_course_id = f"{re.sub(r'[^a-z0-9]+', '_', f.title.lower()).strip('_')}"
            f.url = raw.url
