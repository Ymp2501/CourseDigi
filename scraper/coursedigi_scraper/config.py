"""Loading and validating config.yaml with pydantic."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field


class HttpConfig(BaseModel):
    contact_email: str = "change-me@example.com"
    user_agent: str = "CourseDigiResearchBot/0.1 (+mailto:{contact_email})"
    respect_robots: bool = True
    timeout_seconds: float = 30.0
    min_delay_seconds: float = 3.0
    max_delay_seconds: float = 5.0
    per_host_delay: dict[str, tuple[float, float]] = Field(default_factory=dict)
    max_retries: int = 3
    backoff_base_seconds: float = 5.0
    backoff_max_seconds: float = 120.0
    max_consecutive_failures: int = 3

    @property
    def resolved_user_agent(self) -> str:
        return self.user_agent.format(contact_email=self.contact_email)


class CityConfig(BaseModel):
    name: str
    state: str
    aliases: list[str] = Field(default_factory=list)

    @property
    def all_names(self) -> list[str]:
        return [self.name.lower(), *[a.lower() for a in self.aliases]]


class RoleFamilyConfig(BaseModel):
    keywords: list[str]
    search_queries: list[str] = Field(default_factory=list)


class FilterConfig(BaseModel):
    max_experience_years: float = 2
    require_target_city: bool = True
    include_remote: bool = True
    require_role_family: bool = True
    exclude_title_keywords: list[str] = Field(default_factory=list)


class DedupeConfig(BaseModel):
    similarity_threshold: float = 0.6
    shingle_size: int = 3


class SourceConfig(BaseModel):
    """Per-source settings. Only `enabled` is common; adapters read their own extra keys."""

    model_config = ConfigDict(extra="allow")
    enabled: bool = False

    def get(self, key: str, default: Any = None) -> Any:
        return (self.model_extra or {}).get(key, default)


class CoursesConfig(BaseModel):
    """`courses:` section - course catalogue collection (see courses/ and README)."""

    #: Search terms typed into query-based course sources, one request per term per source.
    search_terms: list[str] = Field(default_factory=list)
    #: Case-insensitive substring of the provider name (or source name) -> recognition.
    #: First match wins; anything unmatched gets `default_recognition`.
    recognition_by_provider: dict[str, str] = Field(default_factory=dict)
    default_recognition: str | None = "completion"
    #: Default cap on requests per source per `courses collect` run (sources may set `max_requests`).
    default_max_requests: int = 100
    #: Opt-in (ToS-sensitive) sources: minimum spacing between requests and request cap.
    #: The spacing is a FLOOR - a source config can make it slower, never faster.
    opt_in_min_delay_seconds: float = 10.0
    opt_in_max_delay_seconds: float = 15.0
    opt_in_max_requests: int = 50
    #: `export` writes only courses with at least one tagged skill (false = all courses).
    export_only_tagged: bool = True
    sources: dict[str, SourceConfig] = Field(default_factory=dict)


class TaggingConfig(BaseModel):
    """`tagging:` section - skill tagging of postings and courses (tagging.py)."""

    title_confidence: float = 1.0          # skill keyword found in the title
    description_confidence: float = 0.6    # ... only in the description (one keyword)
    description_bonus_per_extra_keyword: float = 0.1
    description_confidence_max: float = 0.9
    listed_skill_confidence: float = 0.95  # skill tag listed on the posting card (postings.skills_listed)
    min_confidence: float = 0.5            # skills below this are not exported
    #: Fallback when no roles.yaml job_keywords match: existing role family -> role id, or a
    #: list of candidate ids (the first one present in roles.yaml is used). Unknown ids are
    #: ignored with a warning.
    role_family_to_role: dict[str, str | list[str]] = Field(default_factory=dict)


class DemandConfig(BaseModel):
    """`demand:` section - skill_demand.csv / role_demand.csv."""

    #: Only count postings whose date (posted_at, else first_seen_at) is within this many
    #: days of the newest one. null = all canonical postings.
    window_days: int | None = None


#: Sources whose individual postings may be re-shown (job_listings.csv): the government portal and
#: employers' own public job feeds. Job boards (naukri, indeed, shine, apna, firecrawl_jobs, parallel_jobs, ...)
#: are never listed; their postings only feed the aggregate counts.
DEFAULT_LISTABLE_SOURCES = ["ncs", "schema_org", "greenhouse", "lever", "ashby"]


class ExportsConfig(BaseModel):
    """`exports:` section - rules for the CONTRACT.md exports."""

    listable_sources: list[str] = Field(default_factory=lambda: list(DEFAULT_LISTABLE_SOURCES))


class AppConfig(BaseModel):
    db_path: str = "data/coursedigi.duckdb"
    export_dir: str = "data/exports"
    #: CONTRACT.md exports (skill_demand.csv, role_demand.csv, courses.jsonl) go here.
    contract_export_dir: str = "exports"
    #: shared/ locations, relative to the directory of the config file.
    taxonomy_dir: str = "../shared/taxonomy"
    reference_dir: str = "../shared/reference"
    #: Set by load_config: directory of the config file (for resolving relative paths).
    config_dir: str | None = None
    http: HttpConfig = Field(default_factory=HttpConfig)
    cities: list[CityConfig] = Field(default_factory=list)
    role_families: dict[str, RoleFamilyConfig] = Field(default_factory=dict)
    filters: FilterConfig = Field(default_factory=FilterConfig)
    dedupe: DedupeConfig = Field(default_factory=DedupeConfig)
    sources: dict[str, SourceConfig] = Field(default_factory=dict)
    courses: CoursesConfig = Field(default_factory=CoursesConfig)
    tagging: TaggingConfig = Field(default_factory=TaggingConfig)
    demand: DemandConfig = Field(default_factory=DemandConfig)
    exports: ExportsConfig = Field(default_factory=ExportsConfig)

    def resolve_path(self, value: str | Path) -> Path:
        """Relative paths are taken relative to the config file's directory (else the CWD)."""
        p = Path(value)
        if p.is_absolute() or self.config_dir is None:
            return p
        return Path(self.config_dir) / p

    def city(self, name: str) -> CityConfig | None:
        for c in self.cities:
            if name.lower() in c.all_names:
                return c
        return None


def load_config(path: str | Path = "config.yaml") -> AppConfig:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    data.setdefault("config_dir", str(path.resolve().parent))
    return AppConfig.model_validate(data)
