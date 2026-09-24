"""Web endpoints that are OUT OF SCOPE for v1 (auth, accounts, progress, consent...).

They exist so the full contract from web/README.md is visible in /docs, and answer
501 {"code": "server", "message": "not implemented in v1"}. Use the web app's hybrid mode
(VITE_RECS_API_BASE_URL) to keep these on the in-browser mock.
"""
from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(tags=["not implemented in v1"])

STUBS: list[tuple[str, str]] = [
    ("POST", "/auth/otp"),
    ("POST", "/auth/otp/verify"),
    ("POST", "/accounts"),
    ("POST", "/auth/logout"),
    ("GET", "/me"),
    ("DELETE", "/me"),
    ("PUT", "/me/answers"),
    ("PUT", "/me/reminders"),
    ("PUT", "/me/selected-role"),
    ("GET", "/me/export"),
    ("GET", "/roadmap"),
    ("GET", "/progress"),
    ("PUT", "/progress/courses/{course_id}"),
    ("POST", "/progress/courses/{course_id}/checkins"),
    ("PUT", "/progress/courses/{course_id}/certificate"),
    ("POST", "/outcome"),
    ("POST", "/consent"),
    ("GET", "/consent"),
    ("DELETE", "/consent"),
]


async def not_implemented() -> JSONResponse:
    return JSONResponse({"code": "server", "message": "not implemented in v1"}, status_code=501)


for _method, _path in STUBS:
    router.add_api_route(_path, not_implemented, methods=[_method], name=f"stub {_method} {_path}", include_in_schema=True)
