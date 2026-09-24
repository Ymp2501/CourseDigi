"""Idempotent loaders from shared/ and scraper/exports/ into the app database."""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..config import DataPaths
from .cities import load_cities
from .common import LoadReport
from .courses import load_courses
from .demand import load_demand
from .taxonomy import load_taxonomy


def load_all(session: Session, paths: DataPaths, prune_demand: bool = True) -> list[LoadReport]:
    """Taxonomy -> cities -> courses -> demand (order matters for references)."""
    reports = load_taxonomy(session, paths.skills, paths.roles)
    session.flush()
    reports.append(load_cities(session, paths.cities))
    session.flush()
    reports += load_courses(session, paths.curated, paths.scraped_courses)
    session.flush()
    reports += load_demand(session, paths.skill_demand, paths.role_demand, prune=prune_demand, coverage_path=paths.role_coverage)
    return reports


__all__ = ["LoadReport", "load_all", "load_cities", "load_courses", "load_demand", "load_taxonomy"]
