"""FastAPI app: the recommender part of the web contract (CONTRACT §5) + /health + 501 stubs + /admin/api."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Query, Request
from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

from .. import __version__
from .. import models as m
from ..config import AdminSettings, cors_origins
from ..db import make_engine, make_sessionmaker
from ..recommender import RecConfig, Snapshot, SnapshotCache, recommend, search_cities
from ..recommender.engine import Answers
from ..recommender.snapshot import Bi, CityDef, snapshot_stats
from . import schemas as S
from .errors import ApiError, install_error_handlers
from .stubs import router as stub_router

log = logging.getLogger("coursedigi.api")

RESPONSE_OPTS: dict[str, Any] = {"response_model_by_alias": True, "response_model_exclude_unset": True}


def _city(c: CityDef) -> dict[str, Any]:
    return {"id": c.id, "name": c.name.json(), "state": c.state.json()}


def create_app(
    session_factory: sessionmaker[Session] | None = None,
    rec_config: RecConfig | None = None,
    origins: list[str] | None = None,
    admin_settings: AdminSettings | None = None,
) -> FastAPI:
    # imported here: admin.api imports api.schemas, so a module-level import would be circular
    from ..admin.api import AdminGuardMiddleware, AdminState, SplitCORSMiddleware
    from ..admin.api import router as admin_router

    if session_factory is None:
        session_factory = make_sessionmaker(make_engine())
    cfg = rec_config or RecConfig.from_env()
    cache = SnapshotCache(session_factory, cfg)

    app = FastAPI(
        title="CourseDigi recommendation API",
        version=__version__,
        description="Shapes match web/src/api/types.ts. Auth/progress endpoints are 501 stubs in v1.",
    )
    app.state.cache = cache
    app.state.session_factory = session_factory
    app.state.rec_config = cfg
    admin = admin_settings or AdminSettings()
    app.state.admin = AdminState(admin)
    # innermost first: the admin guard (CSRF header + security headers) runs inside CORS, so CORS
    # headers are added to its 403s too. Learner routes keep their own CORS rules (no credentials).
    learner_origins = origins if origins is not None else cors_origins()
    log.info("CORS: learner origins allowed: %s", learner_origins)
    app.add_middleware(AdminGuardMiddleware)
    app.add_middleware(
        SplitCORSMiddleware,
        learner_origins=learner_origins,
        admin_origins=list(admin.allowed_origins),
    )
    install_error_handlers(app)

    def snap(request: Request) -> Snapshot:
        return request.app.state.cache.get()

    @app.get("/health", tags=["ops"])
    def health(request: Request) -> dict[str, Any]:
        try:
            with request.app.state.session_factory() as s:
                s.execute(text("SELECT 1"))
            data = snapshot_stats(snap(request))
            # Public anyway (browsers see them in every CORS reply); shown so a hosting typo is easy to spot.
            return {"status": "ok", "db": "ok", "data": data, "cors_origins": learner_origins}
        except Exception as e:  # noqa: BLE001 - health must answer, not crash
            log.warning("health check failed: %s", e)
            raise ApiError(503, "server", "database unavailable") from e

    @app.get("/config/skills", response_model=S.SkillsConfig, tags=["reference"], **RESPONSE_OPTS)
    def config_skills(request: Request) -> dict[str, Any]:
        s = snap(request)
        items = []
        for sk in sorted((x for x in s.skills.values() if x.onboarding), key=lambda x: (x.sort_order, x.id)):
            item: dict[str, Any] = {"id": sk.id, "label": (sk.label or sk.name).json()}
            if sk.hint is not None:
                item["hint"] = sk.hint.json()
            items.append(item)
        return {"version": s.skills_version, "skills": items}

    @app.get("/cities", response_model=list[S.City], tags=["reference"], **RESPONSE_OPTS)
    def cities(request: Request, q: str = Query("", max_length=100)) -> list[dict[str, Any]]:
        return [_city(c) for c in search_cities(snap(request), q, limit=20)]

    @app.get("/cities/{city_id}", response_model=S.City, tags=["reference"], **RESPONSE_OPTS)
    def city(request: Request, city_id: str) -> dict[str, Any]:
        c = snap(request).cities.get(city_id)
        if c is None:
            raise ApiError(404, "not_found", f"unknown city {city_id!r}")
        return _city(c)

    @app.get("/roles", response_model=list[S.RoleSummary], tags=["reference"], **RESPONSE_OPTS)
    def roles(request: Request) -> list[dict[str, Any]]:
        return [{"id": r.id, "title": r.title.json()} for r in snap(request).roles.values()]

    @app.get("/courses", response_model=list[S.CourseTitle], tags=["reference"], **RESPONSE_OPTS)
    def courses(request: Request, ids: str = Query("", max_length=4000, description="comma-separated course ids")) -> list[dict[str, Any]]:
        """Titles for course ids (e.g. ids stored in progress). Includes courses that are no longer
        recommendable; unknown ids are left out. At most 100 ids."""
        wanted = [i for i in dict.fromkeys(x.strip() for x in ids.split(",")) if i][:100]
        if not wanted:
            return []
        with request.app.state.session_factory() as s:
            rows = s.execute(select(m.Course.id, m.Course.title_en, m.Course.title_hi).where(m.Course.id.in_(wanted))).all()
        by_id = {r.id: r for r in rows}
        return [{"id": i, "title": Bi.of(by_id[i].title_en, by_id[i].title_hi, i).json()} for i in wanted if i in by_id]

    @app.post("/roadmap/preview", response_model=S.Roadmap, tags=["roadmap"], **RESPONSE_OPTS)
    def roadmap_preview(request: Request, body: S.RoadmapPreviewIn) -> dict[str, Any]:
        answers = Answers.from_web(body.answers.model_dump(by_alias=True, exclude_none=True))
        return recommend(snap(request), answers, body.role_id, cfg)

    app.include_router(stub_router)
    from ..config import admin_enabled

    if admin_enabled():
        app.include_router(admin_router)
        _mount_admin_ui(app)
    return app


def _mount_admin_ui(app: FastAPI) -> None:
    """Serve the built admin app (admin/dist) at /admin/ when ADMIN_STATIC_DIR points to it.
    Same origin as /admin/api, so the SameSite=Strict session cookie works without CORS.
    Registered after the /admin/api router, which therefore still wins for API paths."""
    import os
    from pathlib import Path

    from fastapi.responses import RedirectResponse
    from fastapi.staticfiles import StaticFiles

    static_dir = os.environ.get("ADMIN_STATIC_DIR", "").strip()
    if not static_dir or not (Path(static_dir) / "index.html").is_file():
        return

    @app.get("/admin", include_in_schema=False)
    def _admin_slash() -> RedirectResponse:
        return RedirectResponse("/admin/")

    app.mount("/admin", StaticFiles(directory=static_dir, html=True), name="admin-ui")
