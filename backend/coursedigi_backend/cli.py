"""`coursedigi-backend` command line: migrations, data loads, API server, one-off roadmaps, admin accounts."""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Optional

import typer

from .config import DataPaths, database_url
from .db import make_engine, make_sessionmaker, session_scope

app = typer.Typer(help="CourseDigi back end: database, loaders, recommender API.", no_args_is_help=True)
db_app = typer.Typer(help="Database migrations (Alembic).", no_args_is_help=True)
load_app = typer.Typer(help="Load shared/ data and scraper exports into the database (idempotent).", no_args_is_help=True)
app.add_typer(db_app, name="db")
app.add_typer(load_app, name="load")

from .admin.cli import admin_app, bind as _bind_admin  # noqa: E402

app.add_typer(admin_app, name="admin")

_state: dict = {"url": None}


@app.callback()
def main(
    database_url_opt: Optional[str] = typer.Option(None, "--database-url", envvar="DATABASE_URL", help="SQLAlchemy URL (default: DATABASE_URL or local MySQL)."),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Log every skipped row / warning."),
) -> None:
    _state["url"] = database_url_opt or database_url()
    logging.basicConfig(level=logging.INFO if verbose else logging.ERROR, format="%(levelname)s %(name)s: %(message)s")


def _factory():
    return make_sessionmaker(make_engine(_state["url"]))


_bind_admin(_factory)


def _print(reports) -> None:
    for r in reports:
        typer.echo(r.summary())
        for w in r.warnings[:5]:
            typer.echo(f"    - {w}")
        if len(r.warnings) > 5:
            typer.echo(f"    ... {len(r.warnings) - 5} more warnings (use -v to log all)")


# ------------------------------------------------------------------ db


@db_app.command("upgrade")
def db_upgrade(revision: str = typer.Argument("head")) -> None:
    """Apply migrations up to REVISION (default: head)."""
    from .migrate import upgrade

    upgrade(_state["url"], revision)
    typer.echo(f"database upgraded to {revision}")


@db_app.command("downgrade")
def db_downgrade(revision: str = typer.Argument("base")) -> None:
    """Revert migrations down to REVISION (default: base = empty database)."""
    from .migrate import downgrade

    downgrade(_state["url"], revision)
    typer.echo(f"database downgraded to {revision}")


@db_app.command("current")
def db_current() -> None:
    """Show the current migration revision."""
    from .migrate import current

    current(_state["url"])


# ------------------------------------------------------------------ load

SkillsOpt = typer.Option(None, "--skills", help="skills.yaml (default shared/taxonomy/skills.yaml)")
RolesOpt = typer.Option(None, "--roles", help="roles.yaml (default shared/taxonomy/roles.yaml)")
CitiesOpt = typer.Option(None, "--cities", help="cities.json (default shared/reference/cities.json)")
CuratedOpt = typer.Option(None, "--curated", help="curated courses dir (all *.yaml, courses.yaml wins) or one file (default shared/curated)")
ExportsOpt = typer.Option(None, "--exports", help="scraper exports dir (default scraper/exports)")


def _paths(skills=None, roles=None, cities=None, curated=None, exports=None) -> DataPaths:
    d = DataPaths()
    return DataPaths(
        skills=skills or d.skills, roles=roles or d.roles, cities=cities or d.cities,
        curated=curated or d.curated, exports_dir=exports or d.exports_dir,
    )


@load_app.command("taxonomy")
def load_taxonomy_cmd(skills: Optional[Path] = SkillsOpt, roles: Optional[Path] = RolesOpt) -> None:
    """Load skills.yaml then roles.yaml."""
    from .loader import load_taxonomy

    p = _paths(skills=skills, roles=roles)
    with session_scope(_factory()) as s:
        _print(load_taxonomy(s, p.skills, p.roles))


@load_app.command("cities")
def load_cities_cmd(cities: Optional[Path] = CitiesOpt) -> None:
    """Load cities.json."""
    from .loader import load_cities

    with session_scope(_factory()) as s:
        _print([load_cities(s, _paths(cities=cities).cities)])


@load_app.command("courses")
def load_courses_cmd(curated: Optional[Path] = CuratedOpt, exports: Optional[Path] = ExportsOpt) -> None:
    """Load shared/curated/*.yaml + scraped courses.jsonl (courses.yaml > other curated > scraped, by id or URL)."""
    from .loader import load_courses

    p = _paths(curated=curated, exports=exports)
    with session_scope(_factory()) as s:
        _print(load_courses(s, p.curated, p.scraped_courses))


@load_app.command("demand")
def load_demand_cmd(exports: Optional[Path] = ExportsOpt, prune: bool = typer.Option(True, help="Delete demand rows missing from the export.")) -> None:
    """Load skill_demand.csv + role_demand.csv + role_coverage.csv (each optional)."""
    from .loader import load_demand

    p = _paths(exports=exports)
    with session_scope(_factory()) as s:
        _print(load_demand(s, p.skill_demand, p.role_demand, prune=prune, coverage_path=p.role_coverage))


@load_app.command("jobs")
def load_jobs_cmd(
    exports: Optional[Path] = ExportsOpt,
    counts: Optional[Path] = typer.Option(None, "--counts", help="job_post_counts.csv (default: COURSEDIGI_JOB_POST_COUNTS_CSV or <exports>/job_post_counts.csv)"),
    listings: Optional[Path] = typer.Option(None, "--listings", help="job_listings.csv (default: COURSEDIGI_JOB_LISTINGS_CSV or <exports>/job_listings.csv)"),
    prune: bool = typer.Option(True, help="Delete rows missing from the export."),
) -> None:
    """Load job_post_counts.csv (counts, all sources) + job_listings.csv (listable sources only). Missing files load 0 rows."""
    from .loader import load_job_listings, load_job_post_counts

    p = _paths(exports=exports)
    with session_scope(_factory()) as s:
        _print([load_job_post_counts(s, counts or p.job_post_counts, prune=prune),
                load_job_listings(s, listings or p.job_listings, prune=prune)])


@load_app.command("all")
def load_all_cmd(
    skills: Optional[Path] = SkillsOpt, roles: Optional[Path] = RolesOpt, cities: Optional[Path] = CitiesOpt,
    curated: Optional[Path] = CuratedOpt, exports: Optional[Path] = ExportsOpt,
    prune: bool = typer.Option(True, help="Delete demand rows missing from the export."),
) -> None:
    """taxonomy -> cities -> courses -> demand -> job counts + listings, in one transaction."""
    from .loader import load_all

    with session_scope(_factory()) as s:
        _print(load_all(s, _paths(skills, roles, cities, curated, exports), prune_demand=prune))


# ------------------------------------------------------------------ run


@app.command("serve")
def serve(host: str = "127.0.0.1", port: int = 8000, reload: bool = False) -> None:
    """Run the API with uvicorn."""
    import os

    import uvicorn

    os.environ["DATABASE_URL"] = _state["url"]
    uvicorn.run("coursedigi_backend.main:app", host=host, port=port, reload=reload)


@app.command("recommend")
def recommend_cmd(
    answers_file: Path = typer.Argument(..., help="JSON file with web `Answers` (or {answers, roleId})."),
    role_id: Optional[str] = typer.Option(None, "--role"),
) -> None:
    """Print the Roadmap JSON for one set of answers (debugging / examples)."""
    from .recommender import RecommendationError, load_snapshot, recommend
    from .recommender.config import RecConfig

    data = json.loads(answers_file.read_text(encoding="utf-8"))
    answers = data.get("answers", data)
    role_id = role_id or data.get("roleId")
    with _factory()() as s:
        snap = load_snapshot(s)
    try:
        out = recommend(snap, answers, role_id, RecConfig.from_env())
    except RecommendationError as e:
        typer.echo(f"validation error: {e}", err=True)
        raise typer.Exit(2)
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


@app.command("site-stats")
def site_stats_cmd(
    out: Optional[Path] = typer.Option(None, help="Output file (default: web/src/data/site-stats.json)."),
) -> None:
    """Rewrite the home page's built-in numbers from the data in the repository (in-memory SQLite, no DB needed).
    Run it after updating shared/ or scraper/exports/; tests/test_site_stats.py fails until you do."""
    from .site_stats import SITE_STATS_FILE, write

    stats = write(out or SITE_STATS_FILE)
    typer.echo(json.dumps(stats))


@app.command("examples")
def examples_cmd(
    out: Path = typer.Option(Path(__file__).resolve().parent.parent / "examples", help="Output directory."),
    fixtures: bool = typer.Option(False, "--fixtures", help="Use the test fixtures even if shared/ data exists."),
) -> None:
    """Generate roadmaps for 5 personas into backend/examples/ (in-memory SQLite, no DB needed)."""
    from .examples import generate

    summary = generate(out, prefer_shared=not fixtures)
    typer.echo(f"data source: {summary['dataSource']}")
    for name, p in summary["personas"].items():
        typer.echo(f"{name:<30} role={p['selectedRoleId']} steps={p['steps']} weeks={p['totalWeeks']} cost=Rs{p['totalCostInr']}  roles={p['roles']}")


if __name__ == "__main__":
    app()
