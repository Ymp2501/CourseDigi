"""Course-source registry: maps the names used in `courses.sources` (config.yaml) to adapters.

To add a course source: write a CourseAdapter subclass (or a ListingCourseAdapter for
HTML listing pages) and add it here.
"""
from __future__ import annotations

from .base import CourseAdapter
from .coursera import CourseraAdapter
from .edx import EdxAdapter
from .firecrawl import FirecrawlAdapter
from .india_portals import NielitAdapter, NptelAdapter, SkillIndiaDigitalAdapter, SwayamAdapter
from .industry_portals import (GoogleSkillshopAdapter, GreatLearningAdapter, IbmSkillsBuildAdapter,
                               InfosysSpringboardAdapter, TcsIonAdapter)
from .microsoft_learn import MicrosoftLearnAdapter
from .udemy import UdemyAdapter

COURSE_REGISTRY: dict[str, type[CourseAdapter]] = {
    cls.name: cls
    for cls in (
        MicrosoftLearnAdapter, SwayamAdapter, NptelAdapter, SkillIndiaDigitalAdapter, NielitAdapter,
        IbmSkillsBuildAdapter, GoogleSkillshopAdapter, GreatLearningAdapter, TcsIonAdapter, InfosysSpringboardAdapter,
        # Opt-in only (ToS-sensitive; official APIs with your own credentials where needed):
        CourseraAdapter, EdxAdapter, UdemyAdapter,
        # Paid third-party API (disabled by default, needs FIRECRAWL_API_KEY):
        FirecrawlAdapter,
    )
}
