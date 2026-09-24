"""Free industry programmes: IBM SkillsBuild, Google Skillshop, Great Learning Academy,
TCS iON (Career Edge / digital learning hub), Infosys Springboard.

All are BEST-EFFORT listing-page adapters (extract.ListingCourseAdapter): JSON-LD Course
first, then embedded JSON, then CSS cards. URLs/selectors/keys are unverified guesses
(the build sandbox cannot reach these hosts) and can be overridden in config.yaml.

Fragility:
  * IBM SkillsBuild's catalogue is rendered by JavaScript; only JSON-LD (if present) or
    server-rendered cards will parse.
  * Google Skillshop runs on an LMS (exceedlms.com) with server-rendered catalogue cards.
    Google Digital Garage pages can be added under `pages`.
  * Great Learning Academy is a Next.js site (__NEXT_DATA__). Only courses flagged free are
    marked cost 0; the site also sells paid programmes.
  * TCS iON: WordPress-style search + course pages with JSON-LD; Career Edge is one page.
  * Infosys Springboard is an Angular app and most of the catalogue needs a LOGIN. We never
    log in; expect few or no courses from it.
"""
from __future__ import annotations

import re

from ..models import RawResponse
from .base import CourseFields
from .extract import CardSpec, EmbeddedSpec, ListingCourseAdapter
from .normalise import NOTE_FREE


class IbmSkillsBuildAdapter(ListingCourseAdapter):
    name = "ibm_skillsbuild"
    default_provider = "IBM SkillsBuild"
    hosts = ("skillsbuild.org",)
    free_platform_note = NOTE_FREE  # IBM SkillsBuild: "free" for learners (programme policy)
    default_search_url = "https://skillsbuild.org/adult-learners/explore-learning?search={query}"
    card_spec = CardSpec(card="div.course-card, article.learning-card", title="h3, .card-title", link="a[href]",
                         duration=".duration, .card-duration", language=".language", level=".level")
    fragility = "JS-rendered catalogue; parses JSON-LD or server-rendered cards only"


class GoogleSkillshopAdapter(ListingCourseAdapter):
    name = "google_skillshop"
    default_provider = "Google Skillshop"
    hosts = ("skillshop.exceedlms.com",)
    free_platform_note = NOTE_FREE  # Skillshop training and certifications are free
    default_search_url = "https://skillshop.exceedlms.com/student/catalog/list?search={query}"
    card_spec = CardSpec(
        card="li.catalog-list-item, div.catalog-item",
        title=".catalog-item-title, h3",
        link="a[href]",
        description=".catalog-item-description, .description",
        duration=".catalog-item-duration, .duration",
        language=".catalog-item-language",
    )
    fragility = "LMS catalogue markup; selectors unverified"

    def enrich(self, f: CourseFields, raw: RawResponse) -> None:
        m = re.search(r"/(?:path|catalog/show)/(\d+)", f.url or "")
        if m:
            f.source_course_id = m.group(1)


class GreatLearningAdapter(ListingCourseAdapter):
    name = "great_learning"
    default_provider = "Great Learning Academy"
    hosts = ("www.mygreatlearning.com",)
    default_search_url = "https://www.mygreatlearning.com/academy/search?keyword={query}"
    embedded_spec = EmbeddedSpec(
        title=("name", "title"),
        url=("url", "courseUrl"),
        slug=("slug",),
        id=("id", "courseId"),
        description=("shortDescription", "description"),
        price=("price",),
        free=("isFree", "free"),
        duration=("duration", "courseDuration"),
        languages=("language", "languages"),
        level=("level", "difficulty"),
        # categories/tags also have name+slug; only course objects carry these keys
        require_any=("isFree", "duration", "level"),
        url_prefix="https://www.mygreatlearning.com/academy/learn-for-free/courses/",
    )
    card_spec = CardSpec(card="div.course-card", title="h3, .course-name", link="a[href]",
                         duration=".course-duration", level=".course-level")
    fragility = "Next.js __NEXT_DATA__ keys guessed; site also sells paid programmes"

    def enrich(self, f: CourseFields, raw: RawResponse) -> None:
        f.provider = f.provider or "Great Learning Academy"


class TcsIonAdapter(ListingCourseAdapter):
    name = "tcs_ion"
    default_provider = "TCS iON"
    hosts = ("learning.tcsionhub.in",)
    default_search_url = "https://learning.tcsionhub.in/?s={query}&post_type=courses"
    default_pages = ("https://learning.tcsionhub.in/courses/career-edge-young-professional/",)
    default_follow = r"/courses/[a-z0-9-]+/?$"
    card_spec = CardSpec(card="article.course, div.course-item", title="h2, h3, .course-title", link="a[href]",
                         duration=".duration", price=".price", language=".language")
    fragility = "search markup unverified; course pages expected to carry JSON-LD"

    def enrich(self, f: CourseFields, raw: RawResponse) -> None:
        m = re.search(r"/courses/([a-z0-9-]+)/?$", f.url or "")
        if m:
            f.source_course_id = m.group(1)


class InfosysSpringboardAdapter(ListingCourseAdapter):
    name = "infosys_springboard"
    default_provider = "Infosys Springboard"
    hosts = ("infyspringboard.onwingspan.com",)
    free_platform_note = NOTE_FREE  # Springboard: free for learners (programme policy)
    default_search_url = None  # search needs a login - we never log in
    default_pages = ("https://infyspringboard.onwingspan.com/web/en/page/home",)
    card_spec = CardSpec(card="div.course-card, ws-widget-card-content", title=".course-title, h3", link="a[href]",
                         duration=".duration", language=".language")
    fragility = "Angular app, catalogue mostly behind login; expect 0 courses"

    def enrich(self, f: CourseFields, raw: RawResponse) -> None:
        m = re.search(r"/(lex_[a-z0-9_]+)", f.url or "")
        if m:
            f.source_course_id = m.group(1)
