"""Runtime settings, read from environment variables (see README "Environment variables")."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_DATABASE_URL = "mysql+pymysql://coursedigi:coursedigi@127.0.0.1:3306/coursedigi?charset=utf8mb4"

# backend/coursedigi_backend/config.py -> repo root is two levels above the package dir.
PACKAGE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = PACKAGE_DIR.parent
REPO_ROOT = BACKEND_DIR.parent


def _path(env: str, default: Path) -> Path:
    v = os.environ.get(env)
    return Path(v).expanduser().resolve() if v else default


@dataclass(frozen=True)
class DataPaths:
    """Where the loaders read from. Defaults are relative to the repo root."""

    skills: Path = field(default_factory=lambda: _path("COURSEDIGI_SKILLS_YAML", REPO_ROOT / "shared/taxonomy/skills.yaml"))
    roles: Path = field(default_factory=lambda: _path("COURSEDIGI_ROLES_YAML", REPO_ROOT / "shared/taxonomy/roles.yaml"))
    cities: Path = field(default_factory=lambda: _path("COURSEDIGI_CITIES_JSON", REPO_ROOT / "shared/reference/cities.json"))
    # Directory with curated course files (all *.yaml are loaded, courses.yaml wins), or one file.
    curated: Path = field(default_factory=lambda: _path("COURSEDIGI_CURATED_DIR", REPO_ROOT / "shared/curated"))
    exports_dir: Path = field(default_factory=lambda: _path("COURSEDIGI_EXPORTS_DIR", REPO_ROOT / "scraper/exports"))

    @property
    def scraped_courses(self) -> Path:
        return self.exports_dir / "courses.jsonl"

    @property
    def skill_demand(self) -> Path:
        return self.exports_dir / "skill_demand.csv"

    @property
    def role_demand(self) -> Path:
        return self.exports_dir / "role_demand.csv"

    @property
    def role_coverage(self) -> Path:
        return self.exports_dir / "role_coverage.csv"


PRIMARY_CURATED = "courses.yaml"


def curated_files(path: Path) -> list[Path]:
    """Curated course files in precedence order: courses.yaml first, then the other *.yaml A-Z.
    A file path is returned as-is."""
    if not path.is_dir():
        return [path]
    files = sorted(p for p in path.glob("*.yaml") if p.is_file())
    return sorted(files, key=lambda p: (p.name != PRIMARY_CURATED, p.name))


def database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


def cors_origins() -> list[str]:
    raw = os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://localhost:4173,http://127.0.0.1:5173,http://127.0.0.1:4173")
    return [o.strip() for o in raw.split(",") if o.strip()]


# ------------------------------------------------------------------ admin area (see admin/README.md)


def _flag(env: str, default: bool) -> bool:
    v = os.environ.get(env)
    if v is None or not v.strip():
        return default
    return v.strip().lower() not in ("0", "false", "no", "off")


@dataclass(frozen=True)
class AdminSettings:
    """Admin API security knobs. Defaults are the safe choice; see admin/README.md."""

    # Secure cookie flag. Keep true behind HTTPS; set ADMIN_COOKIE_SECURE=false only for local http.
    cookie_secure: bool = field(default_factory=lambda: _flag("ADMIN_COOKIE_SECURE", True))
    allowed_origins: tuple[str, ...] = field(default_factory=lambda: tuple(
        o.strip() for o in os.environ.get("ADMIN_ALLOWED_ORIGINS", "http://localhost:5174,http://127.0.0.1:5174").split(",") if o.strip()
    ))
    idle_seconds: int = 8 * 3600
    absolute_seconds: int = 24 * 3600
    max_failed_attempts: int = 5
    lockout_seconds: int = 15 * 60
    ip_max_attempts: int = 10
    ip_window_seconds: int = 15 * 60
    # optional scraper/exports/portal_counts.csv shown on the Demand screen
    portal_counts: Path = field(default_factory=lambda: DataPaths().exports_dir / "portal_counts.csv")
