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


class AppConfig(BaseModel):
    db_path: str = "data/coursedigi.duckdb"
    export_dir: str = "data/exports"
    http: HttpConfig = Field(default_factory=HttpConfig)
    cities: list[CityConfig] = Field(default_factory=list)
    role_families: dict[str, RoleFamilyConfig] = Field(default_factory=dict)
    filters: FilterConfig = Field(default_factory=FilterConfig)
    dedupe: DedupeConfig = Field(default_factory=DedupeConfig)
    sources: dict[str, SourceConfig] = Field(default_factory=dict)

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
    return AppConfig.model_validate(data)
