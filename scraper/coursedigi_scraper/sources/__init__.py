"""Source registry: maps the names used in config.yaml to adapter classes.

To add a source: write a module with a SourceAdapter subclass and add it here.
"""
from __future__ import annotations

from .apify_jobs import ApifyJobsAdapter
from .apna import ApnaAdapter
from .ashby import AshbyAdapter
from .base import PostingFields, SourceAdapter, looks_blocked
from .firecrawl_jobs import FirecrawlJobsAdapter
from .greenhouse import GreenhouseAdapter
from .indeed import IndeedAdapter
from .lever import LeverAdapter
from .naukri import NaukriAdapter
from .ncs import NcsAdapter
from .parallel_jobs import ParallelJobsAdapter
from .schema_org import SchemaOrgAdapter
from .shine import ShineAdapter

REGISTRY: dict[str, type[SourceAdapter]] = {
    cls.name: cls
    for cls in (
        GreenhouseAdapter, LeverAdapter, AshbyAdapter, NcsAdapter, SchemaOrgAdapter,
        # Opt-in only (ToS restricted):
        NaukriAdapter, IndeedAdapter, ShineAdapter, ApnaAdapter,
        # Opt-in only (paid API + job boards' ToS):
        FirecrawlJobsAdapter,
        # Import-only (Parallel web-search seed files; job boards' ToS):
        ParallelJobsAdapter,
        # Import-only (Apify actor runs for Indeed / Naukri / NCS; postings keep the board as source):
        ApifyJobsAdapter,
    )
}

__all__ = ["REGISTRY", "SourceAdapter", "PostingFields", "looks_blocked"]
