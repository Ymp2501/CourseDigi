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
    # job_listings.csv; None = <exports_dir>/job_listings.csv. Env: COURSEDIGI_JOB_LISTINGS_CSV.
    job_listings_csv: Path | None = field(default_factory=lambda: _path("COURSEDIGI_JOB_LISTINGS_CSV", None))  # type: ignore[arg-type]
    # job_post_counts.csv; None = <exports_dir>/job_post_counts.csv. Env: COURSEDIGI_JOB_POST_COUNTS_CSV.
    job_post_counts_csv: Path | None = field(default_factory=lambda: _path("COURSEDIGI_JOB_POST_COUNTS_CSV", None))  # type: ignore[arg-type]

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

    @property
    def job_listings(self) -> Path:
        return self.job_listings_csv or self.exports_dir / "job_listings.csv"

    @property
    def job_post_counts(self) -> Path:
        return self.job_post_counts_csv or self.exports_dir / "job_post_counts.csv"


# Scraper sources whose individual postings may be shown (job_listings). Job boards (naukri, indeed, shine, apna,
# firecrawl_jobs, parallel_jobs ...) restrict republishing, so their postings only feed counts. The scraper has
# the same list (scraper/config.yaml exports.listable_sources); the loader re-applies it as a second guard.
DEFAULT_LISTABLE_SOURCES = ("ncs", "schema_org", "greenhouse", "lever", "ashby")


def listable_sources() -> frozenset[str]:
    """COURSEDIGI_LISTABLE_SOURCES (comma-separated) or the default list."""
    raw = os.environ.get("COURSEDIGI_LISTABLE_SOURCES")
    if raw is None:
        return frozenset(DEFAULT_LISTABLE_SOURCES)
    return frozenset(x.strip() for x in raw.split(",") if x.strip())


PRIMARY_CURATED = "courses.yaml"


ADMIN_OVERRIDES_FILE = "admin_overrides.yaml"


def curated_files(path: Path) -> list[Path]:
    """Curated course files in precedence order: admin_overrides.yaml (edits published from the
    admin area) first, then courses.yaml, then the other *.yaml A-Z. A file path is returned as-is."""
    if not path.is_dir():
        return [path]
    files = sorted(p for p in path.glob("*.yaml") if p.is_file())
    return sorted(files, key=lambda p: (p.name != ADMIN_OVERRIDES_FILE, p.name != PRIMARY_CURATED, p.name))


def admin_enabled() -> bool:
    """ADMIN_ENABLED=false removes the whole /admin/api (used on the public deployment: admin runs
    only on the owner's laptop)."""
    return os.environ.get("ADMIN_ENABLED", "true").strip().lower() not in ("0", "false", "no", "off")


def database_url() -> str:
    return normalise_database_url(os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL))


def normalise_database_url(url: str) -> str:
    """Accept the plain `mysql://user:pass@host:port/db?ssl-mode=REQUIRED` URI that hosted MySQL
    providers (e.g. Aiven) show, and turn it into a SQLAlchemy/PyMySQL URL with utf8mb4.
    TLS is configured separately (see mysql_connect_args)."""
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

    if url.startswith("mysql://"):
        url = "mysql+pymysql://" + url[len("mysql://"):]
    if not url.startswith("mysql+pymysql://"):
        return url
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query) if k.lower() not in ("ssl-mode", "sslmode", "ssl_mode")]
    if not any(k == "charset" for k, _ in query):
        query.append(("charset", "utf8mb4"))
    return urlunsplit(parts._replace(query=urlencode(query)))


def mysql_connect_args() -> dict:
    """TLS for hosted MySQL. DATABASE_SSL_CA_PEM = the provider's CA certificate text (paste it into
    the host's secret env var), or DATABASE_SSL_CA = a path to it. The server certificate is verified."""
    pem = os.environ.get("DATABASE_SSL_CA_PEM", "").strip()
    path = os.environ.get("DATABASE_SSL_CA", "").strip()
    if pem:
        import tempfile

        fd, path = tempfile.mkstemp(prefix="db-ca-", suffix=".pem")
        with os.fdopen(fd, "w") as f:
            f.write(pem.replace("\\n", "\n") + "\n")
    if path:
        return {"ssl": {"ca": path, "check_hostname": True}}
    return {}


def cors_origins() -> list[str]:
    raw = os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://localhost:4173,http://127.0.0.1:5173,http://127.0.0.1:4173")
    # Browsers send Origin as scheme://host, lower-case, no slash. Tolerate typos pasted into a hosting
    # dashboard: quotes, spaces/newlines, a trailing slash or path, capitals, semicolons as separators.
    out = []
    for part in raw.replace(";", ",").replace("\n", ",").split(","):
        o = part.strip().strip("'\"").strip()
        if "://" in o:
            scheme, rest = o.split("://", 1)
            o = f"{scheme.lower()}://{rest.split('/', 1)[0].lower()}"
        if o:
            out.append(o)
    return out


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
