"""/admin/api: session-cookie auth, CSRF header check, admin-only CORS, and the admin endpoints.

Security model (details in admin/README.md):
  * login -> random 32-byte token in cookie `cd_admin` (HttpOnly, SameSite=Strict, Path=/admin/api,
    Secure unless ADMIN_COOKIE_SECURE=false); only sha256(token) is stored (admin_sessions).
  * sessions end after 8 h without requests or 24 h after login, whichever is first; logout deletes the row.
  * every non-GET request must send `X-CourseDigi-Admin: 1` (a cross-site form cannot set a custom header,
    and a cross-origin fetch that sets it needs a CORS preflight that only ADMIN_ALLOWED_ORIGINS pass).
  * 5 wrong passwords lock the username for 15 min (unknown usernames behave the same, in memory);
    10 login attempts per client IP per 15 min (in memory, per process).
"""
from __future__ import annotations

import datetime as dt
import threading
import time
from dataclasses import dataclass
from typing import Any, Optional

from fastapi import APIRouter, Body, Depends, Query, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field as PField
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from starlette.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .. import models as m
from ..config import AdminSettings
from ..recommender import RecConfig, search_cities
from ..recommender.config import TRADES_BY_QUALIFICATION
from ..recommender.engine import INTERESTS, QUALIFICATIONS, RELOCATION, SUBJECTS, TEACHING
from ..api import schemas as S
from ..api.errors import ApiError
from . import courses as C
from . import stats
from .debug import recommend_debug
from .security import RateLimiter, dummy_verify, new_token, token_hash, verify_password

PREFIX = "/admin/api"
COOKIE = "cd_admin"
CSRF_HEADER = "x-coursedigi-admin"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
GENERIC_LOGIN_ERROR = "Invalid username or password"
SECURITY_HEADERS = [
    (b"cache-control", b"no-store"),
    (b"pragma", b"no-cache"),
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'"),
]
LAST_SEEN_WRITE_EVERY = 60  # seconds: don't write last_seen_at on every request


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)


def _iso(v: Any) -> Any:
    return v.isoformat() if isinstance(v, (dt.date, dt.datetime)) else v


# ------------------------------------------------------------------ middleware


def is_admin_path(scope: Scope) -> bool:
    return scope["type"] == "http" and (scope["path"] == PREFIX or scope["path"].startswith(PREFIX + "/"))


class SplitCORSMiddleware:
    """Learner routes keep their CORS rules (no credentials); /admin/api gets its own origin list with
    credentials. Replaces a single app-wide CORSMiddleware so neither list leaks into the other."""

    def __init__(self, app: ASGIApp, learner_origins: list[str], admin_origins: list[str]):
        self.learner = CORSMiddleware(
            app, allow_origins=learner_origins, allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            allow_headers=["Content-Type", "Authorization", "Accept"], max_age=600,
        )
        self.admin = CORSMiddleware(
            app, allow_origins=admin_origins, allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Content-Type", "Accept", "X-CourseDigi-Admin"], expose_headers=["Content-Disposition", "Retry-After", "X-Course-Count"],
            max_age=600,
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await (self.admin if is_admin_path(scope) else self.learner)(scope, receive, send)


class AdminGuardMiddleware:
    """For /admin/api only: require the CSRF header on non-GET requests and add security headers."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not is_admin_path(scope):
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                names = {k.lower() for k, _ in message.get("headers", [])}
                message["headers"] = list(message.get("headers", [])) + [(k, v) for k, v in SECURITY_HEADERS if k not in names]
            await send(message)

        if scope["method"] not in SAFE_METHODS:
            headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
            if headers.get(CSRF_HEADER) != "1":
                resp = JSONResponse({"code": "csrf", "message": "missing X-CourseDigi-Admin: 1 header"}, status_code=403)
                await resp(scope, receive, send_with_headers)
                return
        await self.app(scope, receive, send_with_headers)


# ------------------------------------------------------------------ state + auth


class AdminState:
    def __init__(self, settings: AdminSettings):
        self.settings = settings
        self.ip_limiter = RateLimiter(settings.ip_max_attempts, settings.ip_window_seconds)
        # unknown usernames get the same lockout behaviour as real ones (no enumeration via "locked")
        self._ghost: dict[str, tuple[int, float]] = {}
        self._lock = threading.Lock()

    def ghost_locked(self, name: str) -> bool:
        with self._lock:
            n, until = self._ghost.get(name, (0, 0.0))
            return until > time.monotonic()

    def ghost_fail(self, name: str) -> bool:
        """Record a failure for an unknown username. True when that starts a lockout."""
        with self._lock:
            if len(self._ghost) > 10_000:
                self._ghost.clear()
            n, until = self._ghost.get(name, (0, 0.0))
            n += 1
            if n >= self.settings.max_failed_attempts:
                self._ghost[name] = (0, time.monotonic() + self.settings.lockout_seconds)
                return True
            self._ghost[name] = (n, until)
            return False


@dataclass
class AdminCtx:
    id: int
    username: str
    session_id: int
    expires_at: dt.datetime
    last_login_at: dt.datetime | None


def _state(request: Request) -> AdminState:
    return request.app.state.admin


def _session(request: Request) -> Session:
    return request.app.state.session_factory()


def _set_cookie(response: Response, token: str, max_age: int, secure: bool) -> None:
    response.set_cookie(COOKIE, token, max_age=max(0, max_age), path=PREFIX, httponly=True, samesite="strict", secure=secure)


def _clear_cookie(response: Response, secure: bool) -> None:
    response.delete_cookie(COOKIE, path=PREFIX, httponly=True, samesite="strict", secure=secure)


def audit(s: Session, admin_id: int | None, action: str, entity: str | None = None, entity_id: str | None = None,
          before: dict | None = None, after: dict | None = None) -> None:
    s.add(m.AdminAudit(admin_id=admin_id, action=action, entity=entity, entity_id=entity_id, before=before, after=after, at=utcnow()))


def current_admin(request: Request, response: Response) -> AdminCtx:
    st = _state(request)
    token = request.cookies.get(COOKIE)
    if not token:
        raise ApiError(401, "unauthorized", "not signed in")
    now = utcnow()
    with _session(request) as s:
        sess = s.scalar(select(m.AdminSession).where(m.AdminSession.token_hash == token_hash(token)))
        if sess is None:
            raise ApiError(401, "unauthorized", "session expired or signed out")
        idle_end = sess.last_seen_at + dt.timedelta(seconds=st.settings.idle_seconds)
        if sess.expires_at <= now or idle_end <= now:
            s.delete(sess)
            s.commit()
            raise ApiError(401, "unauthorized", "session expired")
        user = s.get(m.AdminUser, sess.admin_id)
        if user is None:
            raise ApiError(401, "unauthorized", "session expired or signed out")
        if (now - sess.last_seen_at).total_seconds() >= LAST_SEEN_WRITE_EVERY:
            sess.last_seen_at = now
            s.commit()
            remaining = int((sess.expires_at - now).total_seconds())
            _set_cookie(response, token, min(st.settings.idle_seconds, remaining), st.settings.cookie_secure)
        return AdminCtx(user.id, user.username, sess.id, sess.expires_at, user.last_login_at)


Admin = Depends(current_admin)


# ------------------------------------------------------------------ router


class LoginIn(BaseModel):
    username: str = PField(..., min_length=1, max_length=191)
    password: str = PField(..., min_length=1, max_length=1024)


class DebugIn(S.RoadmapPreviewIn):
    pass


router = APIRouter(prefix=PREFIX, tags=["admin"])


def _locked_response(seconds: int) -> JSONResponse:
    minutes = max(1, -(-seconds // 60))
    return JSONResponse(
        {"code": "locked", "message": f"Too many failed sign-in attempts. Try again in {minutes} minute{'s' if minutes != 1 else ''}."},
        status_code=429, headers={"Retry-After": str(max(1, seconds))},
    )


def _me(ctx: AdminCtx, settings: AdminSettings) -> dict[str, Any]:
    return {
        "username": ctx.username, "last_login_at": _iso(ctx.last_login_at), "session_expires_at": _iso(ctx.expires_at),
        "idle_timeout_seconds": settings.idle_seconds,
    }


@router.post("/login")
def login(request: Request, body: LoginIn) -> Response:
    st = _state(request)
    ip = request.client.host if request.client else "unknown"
    if not st.ip_limiter.allow(ip):
        wait = st.ip_limiter.retry_after(ip)
        return JSONResponse(
            {"code": "rate_limited", "message": "Too many sign-in attempts from this network. Try again later."},
            status_code=429, headers={"Retry-After": str(wait)},
        )
    name = body.username.strip()
    now = utcnow()
    with _session(request) as s:
        user = s.scalar(select(m.AdminUser).where(func.lower(m.AdminUser.username) == name.lower()))
        if user is None:
            if st.ghost_locked(name.lower()):
                return _locked_response(st.settings.lockout_seconds)
            dummy_verify(body.password)
            if st.ghost_fail(name.lower()):
                return _locked_response(st.settings.lockout_seconds)
            raise ApiError(401, "invalid_credentials", GENERIC_LOGIN_ERROR)
        if user.locked_until is not None and user.locked_until > now:
            return _locked_response(int((user.locked_until - now).total_seconds()))
        if not verify_password(body.password, user.password_hash):
            user.failed_attempts = (user.failed_attempts or 0) + 1
            locked = user.failed_attempts >= st.settings.max_failed_attempts
            if locked:
                user.locked_until = now + dt.timedelta(seconds=st.settings.lockout_seconds)
                user.failed_attempts = 0
            audit(s, user.id, "login.locked" if locked else "login.failed", "admin_user", user.username,
                  after={"ip": ip})
            s.commit()
            if locked:
                return _locked_response(st.settings.lockout_seconds)
            raise ApiError(401, "invalid_credentials", GENERIC_LOGIN_ERROR)
        user.failed_attempts = 0
        user.locked_until = None
        previous_login = user.last_login_at
        user.last_login_at = now
        s.execute(delete(m.AdminSession).where(m.AdminSession.admin_id == user.id, m.AdminSession.expires_at <= now))
        token = new_token()
        sess = m.AdminSession(
            token_hash=token_hash(token), admin_id=user.id, created_at=now, last_seen_at=now,
            expires_at=now + dt.timedelta(seconds=st.settings.absolute_seconds),
            ip=ip[:64], user_agent=(request.headers.get("user-agent") or "")[:255] or None,
        )
        s.add(sess)
        audit(s, user.id, "login", "admin_user", user.username, after={"ip": ip})
        s.commit()
        ctx = AdminCtx(user.id, user.username, sess.id, sess.expires_at, previous_login)
    resp = JSONResponse(_me(ctx, st.settings))
    _set_cookie(resp, token, st.settings.idle_seconds, st.settings.cookie_secure)
    return resp


@router.post("/logout")
def logout(request: Request) -> Response:
    st = _state(request)
    token = request.cookies.get(COOKIE)
    if token:
        with _session(request) as s:
            sess = s.scalar(select(m.AdminSession).where(m.AdminSession.token_hash == token_hash(token)))
            if sess is not None:
                audit(s, sess.admin_id, "logout", "admin_user", None)
                s.delete(sess)
                s.commit()
    resp = JSONResponse({"ok": True})
    _clear_cookie(resp, st.settings.cookie_secure)
    return resp


@router.get("/me")
def me(request: Request, ctx: AdminCtx = Admin) -> dict[str, Any]:
    return _me(ctx, _state(request).settings)


@router.get("/meta")
def meta(request: Request, _: AdminCtx = Admin) -> dict[str, Any]:
    snap = request.app.state.cache.get()
    cfg: RecConfig = request.app.state.rec_config
    with _session(request) as s:
        fields = [{"id": f.id, "name": f.name_en} for f in s.scalars(select(m.Field).order_by(m.Field.sort_order, m.Field.id))]
        skills = [
            {"id": k.id, "name": k.name_en, "label": k.label_en or k.name_en, "category": k.category, "onboarding": k.onboarding}
            for k in s.scalars(select(m.Skill).where(m.Skill.active.is_(True)).order_by(m.Skill.sort_order, m.Skill.id))
        ]
    return {
        "course_enums": {"languages": list(C.LANGS), "device": list(C.DEVICES), "mode": list(C.MODES), "recognition": list(C.RECOGNITION), "level": [1, 2, 3], "cost_type": list(C.COST_TYPES)},
        "editable_fields": list(C.EDITABLE_FIELDS),
        "fields": fields,
        "skills": skills,
        "roles": [{"id": r.id, "title": r.title.en, "field": r.field} for r in snap.roles.values()],
        "answers": {
            "qualification": sorted(QUALIFICATIONS - {"other"}) + ["other"],
            "subject": sorted(SUBJECTS),
            "teaching_quals": sorted(TEACHING),
            "english": ["low", "medium", "high"],
            "device": ["phone", "shared_computer", "own_computer"],
            "relocation": sorted(RELOCATION),
            "hours": list(cfg.weekly_hours),
            "budget": list(cfg.budget_cap_inr),
            "interests": sorted(INTERESTS),
            "trades": {q: sorted(t - {"other"}) + ["other"] for q, t in TRADES_BY_QUALIFICATION.items()},
        },
    }


@router.get("/cities")
def cities(request: Request, q: str = Query("", max_length=100), _: AdminCtx = Admin) -> list[dict[str, Any]]:
    """Same search as the learner GET /cities (admin CORS + auth)."""
    snap = request.app.state.cache.get()
    return [{"id": c.id, "name": c.name.json(), "state": c.state.json()} for c in search_cities(snap, q, limit=20)]


@router.get("/overview")
def overview(request: Request, _: AdminCtx = Admin) -> dict[str, Any]:
    snap = request.app.state.cache.get()
    with _session(request) as s:
        return stats.overview(s, snap)


@router.get("/courses")
def list_courses(
    request: Request, q: str = Query("", max_length=200), provider: str = "", field: str = "",
    status: str = Query("", pattern="^(|incomplete|unverified|paid|free|hindi|inactive|overridden)$"),
    mode: str = Query("", pattern="^(|online|in_person|blended)$"),
    page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=200), _: AdminCtx = Admin,
) -> dict[str, Any]:
    with _session(request) as s:
        return C.list_courses(s, q, provider, field, status, mode, page, page_size)


def _audit_rows(s: Session, limit: int, entity_id: str | None = None) -> list[dict[str, Any]]:
    q = select(m.AdminAudit, m.AdminUser.username).outerjoin(m.AdminUser, m.AdminUser.id == m.AdminAudit.admin_id)
    if entity_id is not None:
        q = q.where(m.AdminAudit.entity == "course", m.AdminAudit.entity_id == entity_id)
    rows = s.execute(q.order_by(m.AdminAudit.id.desc()).limit(limit)).all()
    return [
        {"id": a.id, "at": _iso(a.at), "username": u, "action": a.action, "entity": a.entity, "entity_id": a.entity_id,
         "before": a.before, "after": a.after}
        for a, u in rows
    ]


def _course_detail(request: Request, s: Session, course: m.Course) -> dict[str, Any]:
    rec = C.record(s, course)
    known = set(s.scalars(select(m.Skill.id).where(m.Skill.active.is_(True))))
    ov = s.get(m.CourseOverride, course.id)
    return {
        "course": rec,
        "recommendable": bool(course.active and course.is_complete),
        "missing": C.missing_fields(rec, known),
        "override": {"fields": ov.fields, "updated_by": ov.updated_by, "updated_at": _iso(ov.updated_at)} if ov else None,
        "audit": _audit_rows(s, 50, course.id),
    }


@router.get("/courses/{course_id}")
def get_course(request: Request, course_id: str, _: AdminCtx = Admin) -> dict[str, Any]:
    with _session(request) as s:
        course = s.get(m.Course, course_id)
        if course is None:
            raise ApiError(404, "not_found", f"unknown course {course_id!r}")
        return _course_detail(request, s, course)


def _data_changed(request: Request, s: Session, what: str) -> None:
    """Make every API process rebuild its recommender snapshot (it keys on max(data_loads.id))."""
    s.add(m.DataLoad(kind="admin_edit", source_file=what[-1024:], sha256="", rows_read=1, rows_loaded=1, rows_skipped=0))


@router.patch("/courses/{course_id}")
def patch_course(request: Request, course_id: str, body: dict[str, Any] = Body(...), ctx: AdminCtx = Admin) -> Response:
    with _session(request) as s:
        course = s.get(m.Course, course_id)
        if course is None:
            raise ApiError(404, "not_found", f"unknown course {course_id!r}")
        try:
            res = C.edit_course(s, course, body, ctx.username)
        except C.PatchError as e:
            s.rollback()
            msg = "; ".join(f"{k}: {v[0]}" for k, v in list(e.errors.items())[:5])
            return JSONResponse({"code": "validation", "message": msg, "errors": e.errors}, status_code=422)
        if res["changed"]:
            audit(s, ctx.id, "course.update", "course", course_id, before=res["before"], after=res["after"])
            _data_changed(request, s, f"admin:course:{course_id}")
        s.commit()
        request.app.state.cache.invalidate()
        detail = _course_detail(request, s, course)
    return JSONResponse({**detail, "changed": res["changed"], "warnings": res["warnings"]})


@router.delete("/courses/{course_id}/override")
def delete_override(request: Request, course_id: str, ctx: AdminCtx = Admin) -> dict[str, Any]:
    """Stop re-applying the admin edits of one course. The live row keeps its current values until the
    next `coursedigi-backend load courses` restores the file values."""
    with _session(request) as s:
        ov = s.get(m.CourseOverride, course_id)
        if ov is None:
            raise ApiError(404, "not_found", f"no override for {course_id!r}")
        audit(s, ctx.id, "course.override_removed", "course", course_id, before=dict(ov.fields or {}))
        s.delete(ov)
        s.commit()
    return {"ok": True, "note": "Override removed. File values come back on the next `load courses`."}


@router.post("/overrides/publish")
def publish_overrides(request: Request, ctx: AdminCtx = Admin) -> dict[str, Any]:
    """Write shared/curated/admin_overrides.yaml on this machine; then commit + push it."""
    from ..config import DataPaths

    with _session(request) as s:
        cur = DataPaths().curated
        target, n = C.publish_overrides(s, cur if cur.is_dir() else cur.parent)
        audit(s, ctx.id, "overrides.publish", "file", target.name, None, {"courses": n})
        s.commit()
    return {"path": str(target), "count": n}


@router.get("/overrides/export")
def export_overrides(request: Request, _: AdminCtx = Admin) -> Response:
    with _session(request) as s:
        text, n = C.export_overrides_yaml(s)
    return PlainTextResponse(
        text, media_type="application/x-yaml; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="course_overrides.yaml"', "X-Course-Count": str(n)},
    )


@router.post("/recommend/debug")
def recommend_debug_ep(request: Request, body: DebugIn, _: AdminCtx = Admin) -> dict[str, Any]:
    answers = body.answers.model_dump(by_alias=True, exclude_none=True)
    return recommend_debug(request.app.state.cache.get(), answers, body.role_id, request.app.state.rec_config)


@router.get("/demand")
def demand(request: Request, _: AdminCtx = Admin) -> dict[str, Any]:
    return stats.demand(request.app.state.cache.get(), _state(request).settings.portal_counts)


@router.get("/users/summary")
def users_summary(request: Request, _: AdminCtx = Admin) -> dict[str, Any]:
    with _session(request) as s:
        return stats.users_summary(s)


@router.get("/audit")
def audit_log(request: Request, limit: int = Query(100, ge=1, le=500), entity_id: Optional[str] = None, _: AdminCtx = Admin) -> list[dict[str, Any]]:
    with _session(request) as s:
        return _audit_rows(s, limit, entity_id)
