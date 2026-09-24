"""Admin area: password hashing, CLI, login/lockout/rate limit, sessions, CSRF, CORS, every endpoint,
course edits (validation, audit, overrides surviving `load courses`), YAML export, recommender debug.

Credentials here are test-only dummies."""
from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from typer.testing import CliRunner

from coursedigi_backend import models as m
from coursedigi_backend.admin.security import (
    RateLimiter, hash_password, password_problems, password_warnings, token_hash, verify_password,
)
from coursedigi_backend.api import create_app
from coursedigi_backend.config import AdminSettings
from coursedigi_backend.loader import load_courses
from coursedigi_backend.recommender import load_snapshot, recommend

from conftest import FIX, base_answers

USER = "testadmin"
PASSWORD = "correct-horse-battery-9"
H = {"X-CourseDigi-Admin": "1"}
ADMIN_ORIGIN = "http://localhost:5174"
REPO = Path(__file__).resolve().parents[2]


def settings(**over) -> AdminSettings:
    base = dict(cookie_secure=False, allowed_origins=(ADMIN_ORIGIN, "http://127.0.0.1:5174"), portal_counts=Path("/nonexistent/portal_counts.csv"))
    base.update(over)
    return AdminSettings(**base)


def add_admin(factory, username: str = USER, password: str = PASSWORD) -> int:
    with factory() as s:
        u = m.AdminUser(username=username, password_hash=hash_password(password), failed_attempts=0)
        s.add(u)
        s.commit()
        return u.id


@pytest.fixture
def app_factory(loaded):
    factory, _ = loaded
    add_admin(factory)

    def make(**over):
        return TestClient(create_app(session_factory=factory, origins=["http://localhost:5173"], admin_settings=settings(**over)))

    return factory, make


@pytest.fixture
def anon(app_factory):
    return app_factory[1]()


@pytest.fixture
def client(app_factory):
    c = app_factory[1]()
    r = login(c)
    assert r.status_code == 200, r.text
    return c


def login(c, username=USER, password=PASSWORD):
    return c.post("/admin/api/login", json={"username": username, "password": password}, headers=H)


# ------------------------------------------------------------------ hashing


def test_hash_and_verify():
    h = hash_password(PASSWORD)
    algo, n, r, p, salt, key = h.split("$")
    assert (algo, n, r, p) == ("scrypt", "16384", "8", "1")
    import base64

    assert len(base64.b64decode(salt)) == 16 and len(base64.b64decode(key)) == 64
    assert verify_password(PASSWORD, h)
    assert not verify_password(PASSWORD + "x", h)
    assert hash_password(PASSWORD) != h  # random salt
    for bad in ("", "scrypt$1$2", "bcrypt$16384$8$1$AAAA$AAAA", "scrypt$16384$8$1$!!!$AAAA", h.replace("16384", "1000")):
        assert not verify_password(PASSWORD, bad)


def test_password_rules():
    assert password_problems("short-pass1")  # 11 chars
    assert not password_problems("twelve-chars")
    assert any("username" in w for w in password_warnings("xx-testadmin-xx", "TestAdmin"))
    assert any("coursedigi" in w for w in password_warnings("my-CourseDigi-pass", "someone"))
    assert not password_warnings(PASSWORD, USER)


def test_rate_limiter_window():
    now = [0.0]
    rl = RateLimiter(2, 10, clock=lambda: now[0])
    assert rl.allow("a") and rl.allow("a") and not rl.allow("a")
    assert rl.allow("b")
    now[0] = 10.5
    assert rl.allow("a")


# ------------------------------------------------------------------ CLI


def test_cli_admin_commands(tmp_path, monkeypatch):
    from coursedigi_backend.cli import app as cli
    from coursedigi_backend.migrate import upgrade

    url = f"sqlite:///{tmp_path / 'admin.db'}"
    upgrade(url)  # includes 0007_admin
    run = CliRunner().invoke
    monkeypatch.setenv("CD_TEST_ADMIN_PW", PASSWORD)
    r = run(cli, ["--database-url", url, "admin", "create-user", "--username", USER, "--password-env", "CD_TEST_ADMIN_PW"])
    assert r.exit_code == 0, r.output
    assert PASSWORD not in r.output
    r = run(cli, ["--database-url", url, "admin", "create-user", "--username", "TESTADMIN", "--password-env", "CD_TEST_ADMIN_PW"])
    assert r.exit_code == 1  # usernames are unique case-insensitively
    monkeypatch.setenv("CD_TEST_SHORT", "too-short")
    r = run(cli, ["--database-url", url, "admin", "create-user", "--username", "other", "--password-env", "CD_TEST_SHORT"])
    assert r.exit_code == 2 and "at least 12" in r.output
    r = run(cli, ["--database-url", url, "admin", "create-user", "--username", "other", "--password-env", "CD_UNSET_VAR"])
    assert r.exit_code == 2
    monkeypatch.setenv("CD_TEST_WEAK", "other-coursedigi-1")
    r = run(cli, ["--database-url", url, "admin", "create-user", "--username", "other", "--password-env", "CD_TEST_WEAK"])
    assert r.exit_code == 0 and "weak password" in r.output  # warned, not blocked
    r = run(cli, ["--database-url", url, "admin", "create-user", "--help"])
    assert "--password-env" in r.output and "--password " not in r.output.replace("--password-env", "")

    from coursedigi_backend.db import make_engine, make_sessionmaker

    factory = make_sessionmaker(make_engine(url))
    with factory() as s:
        u = s.scalar(select(m.AdminUser).where(m.AdminUser.username == USER))
        assert u.password_hash.startswith("scrypt$") and verify_password(PASSWORD, u.password_hash)
        s.add(m.AdminSession(token_hash="x" * 64, admin_id=u.id, expires_at=dt.datetime(2099, 1, 1), last_seen_at=dt.datetime(2099, 1, 1)))
        s.commit()
    r = run(cli, ["--database-url", url, "admin", "list-users"])
    assert r.exit_code == 0 and USER in r.output and "scrypt" not in r.output and "sessions 1" in r.output
    r = run(cli, ["--database-url", url, "admin", "revoke-sessions", "--username", USER])
    assert r.exit_code == 0 and "1 session(s) revoked" in r.output
    monkeypatch.setenv("CD_TEST_NEW_PW", "another-long-passphrase")
    r = run(cli, ["--database-url", url, "admin", "set-password", "--username", USER, "--password-env", "CD_TEST_NEW_PW"])
    assert r.exit_code == 0, r.output
    with factory() as s:
        u = s.scalar(select(m.AdminUser).where(m.AdminUser.username == USER))
        assert verify_password("another-long-passphrase", u.password_hash) and not verify_password(PASSWORD, u.password_hash)
        actions = list(s.scalars(select(m.AdminAudit.action).order_by(m.AdminAudit.id)))
        assert actions == ["user.create", "user.create", "user.revoke_sessions", "user.set_password"]
    from coursedigi_backend.migrate import downgrade

    downgrade(url, "0006")  # 0007 is reversible


def test_cli_prompts_twice(tmp_path, monkeypatch):
    from coursedigi_backend.cli import app as cli
    from coursedigi_backend.migrate import upgrade

    url = f"sqlite:///{tmp_path / 'admin.db'}"
    upgrade(url)
    answers = iter([PASSWORD, "something-else-entirely"])
    monkeypatch.setattr("getpass.getpass", lambda prompt="": next(answers))
    r = CliRunner().invoke(cli, ["--database-url", url, "admin", "create-user", "--username", USER])
    assert r.exit_code == 2 and "do not match" in r.output
    answers = iter([PASSWORD, PASSWORD])
    r = CliRunner().invoke(cli, ["--database-url", url, "admin", "create-user", "--username", USER])
    assert r.exit_code == 0, r.output


# ------------------------------------------------------------------ login / sessions


def test_login_success_sets_hardened_cookie(app_factory):
    factory, make = app_factory
    c = make(cookie_secure=True)  # the default
    r = login(c)
    assert r.status_code == 200
    assert r.json()["username"] == USER
    sc = r.headers["set-cookie"]
    for part in ("cd_admin=", "HttpOnly", "SameSite=strict", "Path=/admin/api", "Max-Age=28800", "Secure"):
        assert part.lower() in sc.lower(), sc
    token = sc.split("cd_admin=", 1)[1].split(";", 1)[0].strip('"')
    assert len(token) >= 43
    with factory() as s:
        sess = s.scalars(select(m.AdminSession)).one()
        assert sess.token_hash == hashlib.sha256(token.encode()).hexdigest() != token  # only the hash is stored
        assert (sess.expires_at - sess.created_at) == dt.timedelta(hours=24)
        assert s.scalar(select(m.AdminUser.last_login_at)) is not None
    assert r.headers["cache-control"] == "no-store"


def test_login_insecure_cookie_flag_off(app_factory):
    r = login(app_factory[1]())
    assert "secure" not in r.headers["set-cookie"].lower()


def test_login_failures_are_generic(anon):
    wrong = login(anon, password="wrong-password-123")
    unknown = login(anon, username="nobody-here", password="wrong-password-123")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"code": "invalid_credentials", "message": "Invalid username or password"}
    assert "set-cookie" not in wrong.headers
    assert login(anon, username="TestAdmin").status_code == 200  # case-insensitive username


def test_lockout_after_five_failures(app_factory):
    factory, make = app_factory
    c = make()
    for _ in range(4):
        assert login(c, password="nope-nope-nope").status_code == 401
    r = login(c, password="nope-nope-nope")
    assert r.status_code == 429 and r.json()["code"] == "locked" and "15 minutes" in r.json()["message"]
    assert int(r.headers["retry-after"]) > 0
    assert login(c).status_code == 429  # even the right password while locked
    with factory() as s:
        u = s.scalar(select(m.AdminUser))
        assert u.locked_until is not None
        u.locked_until = dt.datetime(2000, 1, 1)  # lock expired
        s.commit()
    assert login(c).status_code == 200
    with factory() as s:
        assert "login.locked" in set(s.scalars(select(m.AdminAudit.action)))


def test_unknown_usernames_lock_the_same_way(anon):
    for _ in range(4):
        assert login(anon, username="ghost", password="nope-nope-nope").status_code == 401
    r = login(anon, username="ghost", password="nope-nope-nope")
    assert r.status_code == 429 and r.json()["code"] == "locked"


def test_per_ip_rate_limit(app_factory):
    c = app_factory[1]()
    for i in range(10):
        assert login(c, username=f"user{i}", password="nope-nope-nope").status_code == 401
    r = login(c)
    assert r.status_code == 429 and r.json()["code"] == "rate_limited" and "retry-after" in r.headers


def test_me_and_session_expiry(app_factory, client):
    factory, _ = app_factory
    assert client.get("/admin/api/me").json()["username"] == USER
    with factory() as s:
        sess = s.scalars(select(m.AdminSession)).one()
        sess.last_seen_at = sess.last_seen_at - dt.timedelta(hours=8, minutes=1)  # idle too long
        s.commit()
    r = client.get("/admin/api/me")
    assert r.status_code == 401 and r.json()["code"] == "unauthorized"
    with factory() as s:
        assert s.scalar(select(func.count()).select_from(m.AdminSession)) == 0  # expired row removed
    assert login(client).status_code == 200
    with factory() as s:
        sess = s.scalars(select(m.AdminSession)).one()
        sess.expires_at = dt.datetime(2000, 1, 1)  # absolute limit reached
        s.commit()
    assert client.get("/admin/api/me").status_code == 401


def test_idle_refresh_updates_last_seen(app_factory, client):
    factory, _ = app_factory
    with factory() as s:
        sess = s.scalars(select(m.AdminSession)).one()
        sess.last_seen_at = sess.last_seen_at - dt.timedelta(hours=7)
        s.commit()
        old = sess.last_seen_at
    r = client.get("/admin/api/me")
    assert r.status_code == 200 and "cd_admin=" in r.headers.get("set-cookie", "")
    with factory() as s:
        assert s.scalars(select(m.AdminSession)).one().last_seen_at > old


def test_logout_revokes_session(app_factory, client):
    factory, make = app_factory
    token = client.cookies.get("cd_admin")
    r = client.post("/admin/api/logout", headers=H)
    assert r.status_code == 200
    assert "max-age=0" in r.headers["set-cookie"].lower()  # cookie cleared in the browser too
    with factory() as s:
        assert s.scalar(select(func.count()).select_from(m.AdminSession)) == 0
    other = make()
    other.cookies.set("cd_admin", token, path="/admin/api")
    assert other.get("/admin/api/me").status_code == 401  # the old token is dead server-side
    with factory() as s:
        assert {"login", "logout"} <= set(s.scalars(select(m.AdminAudit.action)))


def test_forged_cookie_rejected(anon):
    anon.cookies.set("cd_admin", "forged-token-value", path="/admin/api")
    assert anon.get("/admin/api/me").status_code == 401


# ------------------------------------------------------------------ CSRF / CORS / headers


def test_csrf_header_required_on_non_get(client):
    r = client.post("/admin/api/logout")
    assert r.status_code == 403 and r.json()["code"] == "csrf"
    r = client.patch("/admin/api/courses/pmgdisha", json={"notes": "x"})
    assert r.status_code == 403
    r = client.patch("/admin/api/courses/pmgdisha", json={"notes": "x"}, headers={"X-CourseDigi-Admin": "yes"})
    assert r.status_code == 403
    r = client.post("/admin/api/login", json={"username": USER, "password": PASSWORD}, headers={})
    assert r.status_code == 403  # login too
    assert client.get("/admin/api/me").status_code == 200  # GET needs no header


def test_admin_cors(anon):
    pre = {"Access-Control-Request-Method": "PATCH", "Access-Control-Request-Headers": "content-type,x-coursedigi-admin"}
    r = anon.options("/admin/api/courses/pmgdisha", headers={"Origin": ADMIN_ORIGIN, **pre})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == ADMIN_ORIGIN
    assert r.headers["access-control-allow-credentials"] == "true"
    assert "x-coursedigi-admin" in r.headers["access-control-allow-headers"].lower()
    for bad in ("http://evil.example", "http://localhost:5173"):  # learner origin is not an admin origin
        r = anon.options("/admin/api/courses/pmgdisha", headers={"Origin": bad, **pre})
        assert r.status_code == 400 and "access-control-allow-origin" not in r.headers
        r = anon.get("/admin/api/me", headers={"Origin": bad})
        assert "access-control-allow-origin" not in r.headers
    r = anon.get("/admin/api/me", headers={"Origin": ADMIN_ORIGIN})
    assert r.headers["access-control-allow-origin"] == ADMIN_ORIGIN and r.status_code == 401
    # learner CORS unchanged: no credentials, admin origin not added
    r = anon.options("/roles", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-credentials" not in r.headers
    r = anon.options("/roles", headers={"Origin": ADMIN_ORIGIN, "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in r.headers


def test_security_headers_only_on_admin(anon):
    r = anon.get("/admin/api/me")
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["cache-control"] == "no-store"
    assert "x-frame-options" not in anon.get("/roles").headers


ENDPOINTS = [
    ("GET", "/admin/api/me"), ("GET", "/admin/api/meta"), ("GET", "/admin/api/cities?q=jai"), ("GET", "/admin/api/overview"),
    ("GET", "/admin/api/courses"), ("GET", "/admin/api/courses/pmgdisha"), ("PATCH", "/admin/api/courses/pmgdisha"),
    ("DELETE", "/admin/api/courses/pmgdisha/override"), ("GET", "/admin/api/overrides/export"),
    ("POST", "/admin/api/recommend/debug"), ("GET", "/admin/api/demand"), ("GET", "/admin/api/users/summary"),
    ("GET", "/admin/api/audit"),
]


@pytest.mark.parametrize("method,path", ENDPOINTS)
def test_every_endpoint_needs_a_session(anon, method, path):
    body = {"answers": base_answers()} if path.endswith("debug") else {"notes": "x"}
    r = anon.request(method, path, headers=H, json=None if method in ("GET", "DELETE") else body)
    assert r.status_code == 401, (method, path, r.text)
    assert r.json()["code"] == "unauthorized"


# ------------------------------------------------------------------ read endpoints


def test_overview(client):
    body = client.get("/admin/api/overview").json()
    c = body["courses"]
    assert c["total"] >= c["active"] >= c["recommendable"] > 0
    assert c["free"] > 0 and c["hindi"] > 0 and "online" in c["by_mode"]
    assert set(c["missing"]) <= {"cost_inr", "total_hours", "languages", "device", "skills"}
    assert body["taxonomy"]["roles"] == 8 and body["taxonomy"]["cities"] > 0
    assert body["demand"]["cities"] and body["demand"]["cities"][0]["postings"] >= 0
    assert body["data_loads"] and body["users"] == {"users": 0, "users_with_answers": 0, "progress_rows": 0, "outcomes": 0}
    assert c["overrides"] == 0


def test_course_list_filters(client):
    r = client.get("/admin/api/courses", params={"page_size": 5})
    body = r.json()
    assert body["total"] > 5 and len(body["items"]) == 5 and body["pages"] >= 2
    item = body["items"][0]
    for k in ("id", "title_en", "missing", "recommendable", "source_file", "has_override"):
        assert k in item
    ids = lambda **p: [x["id"] for x in client.get("/admin/api/courses", params={"page_size": 200, **p}).json()["items"]]  # noqa: E731
    assert ids(q="excel") and all("excel" in i for i in ids(q="excel"))
    assert ids(q="मोबाइल") == ["excel_free_hi_phone"]  # Hindi title search
    assert "tally_nsdc_paid" in ids(status="paid") and "tally_nsdc_paid" not in ids(status="free")
    assert all(not x["recommendable"] or not x["active"] for x in client.get("/admin/api/courses", params={"status": "incomplete", "page_size": 200}).json()["items"])
    assert "pmgdisha" in ids(status="hindi") and "typing_tutor" not in ids(status="hindi")
    assert ids(provider="PMGDISHA") == ["pmgdisha"]
    assert "pmgdisha" in ids(field="it_support")
    assert client.get("/admin/api/courses", params={"status": "bogus"}).status_code == 422


def test_course_detail_and_404(client):
    r = client.get("/admin/api/courses/pmgdisha")
    body = r.json()
    assert body["course"]["skills"] == ["computer_basics", "internet_email"] and body["override"] is None
    assert body["recommendable"] is True and body["missing"] == []
    assert client.get("/admin/api/courses/nope").status_code == 404


def test_meta_and_cities(client):
    meta = client.get("/admin/api/meta").json()
    assert "phone" in meta["course_enums"]["device"] and meta["fields"] and meta["skills"]
    assert "electrician" in meta["answers"]["trades"]["iti"] and meta["answers"]["hours"]
    assert [c["id"] for c in client.get("/admin/api/cities", params={"q": "jai"}).json()] == ["jaipur"]


def test_users_summary_placeholder(client):
    body = client.get("/admin/api/users/summary").json()
    assert body["placeholder"] is True
    assert body["counts"] == {"users": 0, "users_with_answers": 0, "progress_rows": 0, "outcomes": 0}


def test_demand_with_portal_counts(app_factory, tmp_path):
    p = tmp_path / "portal_counts.csv"
    p.write_text("city_id,role_id,domain,count,text,fetched_at\njaipur,data_entry,apna.co,56,56 jobs,2026-09-24T10:00:00Z\n", encoding="utf-8")
    c = app_factory[1](portal_counts=p)
    assert login(c).status_code == 200
    body = c.get("/admin/api/demand").json()
    assert body["portal_counts_available"] is True
    jaipur = next(x for x in body["cities"] if x["city_id"] == "jaipur")
    de = next(r for r in jaipur["roles"] if r["role_id"] == "data_entry")
    assert de["portal_counts"] == [{"domain": "apna.co", "count": 56, "text": "56 jobs", "fetched_at": "2026-09-24T10:00:00Z"}]
    assert len(de["top_skills"]) <= 5 and all(0 <= s["share"] <= 1 for s in de["top_skills"])
    assert {"sampled", "postings", "title"} <= set(de)
    c2 = app_factory[1]()
    login(c2)
    assert c2.get("/admin/api/demand").json()["portal_counts_available"] is False
    assert "portal_counts" not in c2.get("/admin/api/demand").json()["cities"][0]["roles"][0]


# ------------------------------------------------------------------ edits


def test_patch_validation_errors(client):
    def bad(body, field):
        r = client.patch("/admin/api/courses/pmgdisha", json=body, headers=H)
        assert r.status_code == 422, r.text
        assert r.json()["code"] == "validation" and field in r.json()["errors"], r.json()
    bad({"device": "tablet"}, "device")
    bad({"mode": "offline"}, "mode")
    bad({"languages": ["fr"]}, "languages")
    bad({"languages": []}, "languages")
    bad({"skills": ["not_a_skill"]}, "skills")
    bad({"fields": []}, "fields")
    bad({"fields": ["nope"]}, "fields")
    bad({"cost_inr": -5}, "cost_inr")
    bad({"cost_inr": 1.5}, "cost_inr")
    bad({"cost_inr": True}, "cost_inr")
    bad({"total_hours": 0}, "total_hours")
    bad({"level": 4}, "level")
    bad({"url": "ftp://x"}, "url")
    bad({"title_en": "  "}, "title_en")
    bad({"credential_hi": "Only English here"}, "credential_hi")
    bad({"prerequisites": ["pmgdisha"]}, "prerequisites")
    bad({"prerequisites": ["missing_course"]}, "prerequisites")
    bad({"free_alternative_id": "pmgdisha"}, "free_alternative_id")
    bad({"free_alternative_id": "missing_course"}, "free_alternative_id")
    bad({"verified_at": "24/09/2026"}, "verified_at")
    bad({"verified": False, "notes": ""}, "notes")
    bad({"provider": "Someone"}, "provider")  # not editable
    bad({"id": "renamed"}, "id")
    bad({"schedule_hours_per_week": 80}, "schedule_hours_per_week")
    r = client.patch("/admin/api/courses/tally_nsdc_paid", json={"cost_inr": 3500}, headers=H)
    assert r.status_code == 422 and "why_paid_en" in r.json()["errors"]  # paid + free alternative => why_paid
    r = client.patch("/admin/api/courses/typing_tutor", json={"prerequisites": []}, headers=H)
    assert r.status_code == 200
    r = client.patch("/admin/api/courses/pmgdisha", json={"prerequisites": ["typing_tutor"]}, headers=H)
    assert r.status_code == 200  # typing_tutor no longer depends on pmgdisha
    r = client.patch("/admin/api/courses/typing_tutor", json={"prerequisites": ["pmgdisha"]}, headers=H)
    assert r.status_code == 422 and "cycle" in r.json()["errors"]["prerequisites"][0]
    assert client.patch("/admin/api/courses/nope", json={"notes": "x"}, headers=H).status_code == 404


def test_patch_applies_audits_and_survives_reload(app_factory, client):
    factory, _ = app_factory
    body = {
        "cost_inr": 3500, "why_paid_en": "Government certificate employers ask for",
        "why_paid_hi": "सरकारी सर्टिफ़िकेट जो नौकरी देने वाले माँगते हैं", "total_hours": 55, "languages": ["en", "hi"],
        "skills": ["tally_gst", "accounting_basics"], "notes": "checked by admin",
    }
    r = client.patch("/admin/api/courses/tally_nsdc_paid", json=body, headers=H)
    assert r.status_code == 200, r.text
    out = r.json()
    assert set(out["changed"]) == {"cost_inr", "why_paid_en", "why_paid_hi", "total_hours", "skills", "notes"}  # languages unchanged
    assert out["course"]["cost_inr"] == 3500 and out["course"]["skills"] == ["accounting_basics", "tally_gst"]
    assert out["override"]["fields"]["cost_inr"] == 3500 and out["override"]["updated_by"] == USER
    assert out["audit"][0]["action"] == "course.update" and out["audit"][0]["before"]["cost_inr"] == 3000
    # second edit merges into the same override
    assert client.patch("/admin/api/courses/tally_nsdc_paid", json={"level": 3}, headers=H).status_code == 200
    # the recommender snapshot sees the edit at once
    snap = client.app.state.cache.get()
    assert snap.courses["tally_nsdc_paid"].cost_inr == 3500 and "accounting_basics" in snap.courses["tally_nsdc_paid"].skills

    with factory() as s:  # reloading the files must not wipe the admin edit
        reports = load_courses(s, FIX / "curated", FIX / "courses.jsonl")
        s.commit()
        ov_rep = reports[-1]
        assert ov_rep.kind == "course_overrides" and ov_rep.rows_loaded == 1
        c = s.get(m.Course, "tally_nsdc_paid")
        assert (c.cost_inr, c.total_hours, c.level, c.notes) == (3500, 55, 3, "checked by admin")
        assert set(s.scalars(select(m.CourseSkill.skill_id).where(m.CourseSkill.course_id == "tally_nsdc_paid"))) == {"tally_gst", "accounting_basics"}
        assert c.title_en == "Tally Prime with GST (NSDC)"  # untouched fields still come from the file
        assert s.scalar(select(func.count()).select_from(m.AdminAudit).where(m.AdminAudit.action == "course.update")) == 2


def test_override_for_unknown_course_is_kept_and_reported(loaded):
    factory, _ = loaded
    with factory() as s:
        s.add(m.CourseOverride(course_id="gone_course", fields={"notes": "x"}))
        s.add(m.CourseOverride(course_id="pmgdisha", fields={"total_hours": 25, "skills": ["computer_basics", "retired_skill"]}))
        s.commit()
        reports = load_courses(s, FIX / "curated", FIX / "courses.jsonl")
        s.commit()
        rep = reports[-1]
        assert rep.rows_read == 2 and rep.rows_loaded == 1 and rep.rows_skipped == 1
        assert any("gone_course" in w for w in rep.warnings) and any("retired_skill" in w for w in rep.warnings)
        assert s.get(m.CourseOverride, "gone_course") is not None
        assert s.get(m.Course, "pmgdisha").total_hours == 25


def test_patch_can_make_course_incomplete_and_back(client):
    r = client.patch("/admin/api/courses/pmgdisha", json={"device": None}, headers=H)
    assert r.status_code == 200 and r.json()["recommendable"] is False and "device" in r.json()["missing"]
    assert any("not recommendable" in w for w in r.json()["warnings"])
    assert "pmgdisha" not in client.app.state.cache.get().courses
    r = client.patch("/admin/api/courses/pmgdisha", json={"device": "phone"}, headers=H)
    assert r.json()["recommendable"] is True


def test_no_change_writes_nothing(app_factory, client):
    factory, _ = app_factory
    r = client.patch("/admin/api/courses/pmgdisha", json={"device": "phone"}, headers=H)
    assert r.status_code == 200 and r.json()["changed"] == []
    with factory() as s:
        assert s.scalar(select(func.count()).select_from(m.CourseOverride)) == 0


def test_delete_override(app_factory, client):
    assert client.delete("/admin/api/courses/pmgdisha/override", headers=H).status_code == 404
    client.patch("/admin/api/courses/pmgdisha", json={"total_hours": 21}, headers=H)
    r = client.delete("/admin/api/courses/pmgdisha/override", headers=H)
    assert r.status_code == 200
    factory, _ = app_factory
    with factory() as s:
        load_courses(s, FIX / "curated", FIX / "courses.jsonl")
        s.commit()
        assert s.get(m.Course, "pmgdisha").total_hours == 20  # file value back


def _validate_module():
    spec = importlib.util.spec_from_file_location("shared_validate", REPO / "shared" / "validate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_export_yaml_parses_and_validates(client):
    client.patch("/admin/api/courses/pmgdisha", json={"total_hours": 22, "notes": "hours re-checked"}, headers=H)
    client.patch("/admin/api/courses/excel_free_hi_phone", json={"verified": True, "verified_at": "2026-09-24", "credential_hi": "पूरा करने का सर्टिफ़िकेट"}, headers=H)
    r = client.get("/admin/api/overrides/export")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    assert r.headers["content-type"].startswith("application/x-yaml")
    doc = yaml.safe_load(r.text)
    assert doc["version"] == 1 and [c["id"] for c in doc["courses"]] == ["excel_free_hi_phone", "pmgdisha"]
    rec = doc["courses"][1]
    assert rec["total_hours"] == 22 and rec["title"] == {"en": "Digital literacy (PMGDISHA)", "hi": "डिजिटल साक्षरता (PMGDISHA)"}
    assert list(rec)[:5] == ["id", "title", "provider", "url", "cost_inr"]
    v = _validate_module()
    skills = {s["id"]: s for s in yaml.safe_load((FIX / "skills.yaml").read_text(encoding="utf-8"))["skills"]}
    fields = {f["id"]: f for f in yaml.safe_load((FIX / "roles.yaml").read_text(encoding="utf-8"))["fields"]}
    v.errors.clear()
    courses = v.validate_courses(doc, skills, fields)
    assert set(courses) == {"pmgdisha", "excel_free_hi_phone"}
    assert v.errors == [], v.errors


# ------------------------------------------------------------------ recommender debug


PERSONAS = [
    base_answers(),
    base_answers(qualification="graduate", subject="commerce", english="high", device="own_computer", budget="5000", interests=["numbers"]),
    base_answers(qualification="iti", trade="electrician", english="low", device="phone", relocation="state", cityId="jaipur"),
    base_answers(skills=["computer_basics", "excel_basic"], hours="20plus", cityId="lucknow", relocation="india"),
]


@pytest.mark.parametrize("answers", PERSONAS)
def test_debug_does_not_change_learner_output(snap, answers):
    plain = recommend(snap, answers)
    dbg: dict = {}
    assert recommend(snap, answers, debug=dbg) == plain
    assert dbg["evals"] and "components" in dbg


def test_debug_endpoint(client):
    answers = base_answers(qualification="class12", english="low", device="phone")
    preview = client.post("/roadmap/preview", json={"answers": answers}).json()
    r = client.post("/admin/api/recommend/debug", json={"answers": answers}, headers=H)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["roadmap"] == preview  # identical to what learners get
    d = body["debug"]
    assert d["roles"] and d["excluded"]
    role = d["roles"][0]
    names = [c["name"] for c in role["components"]]
    assert names == ["demand", "interest", "skills", "speed", "subject", "trade", "stretch", "uncovered", "blocked", "overqualification"]
    assert role["score"] == pytest.approx(sum(c["contribution"] for c in role["components"]), abs=1e-3)
    assert role["plan"]["trace"] and role["demand"]["text"]
    assert any(x["selected"] for x in d["roles"])
    ex = d["excluded"][0]
    assert ex["reason"] in ("qualification", "subject", "teaching_qual", "english", "device", "device_training") and ex["detail"]
    assert "all" in d["held_skills"] and d["weekly_hours"] == preview["weeklyHours"]
    r = client.post("/admin/api/recommend/debug", json={"answers": {**answers, "cityId": "atlantis"}}, headers=H)
    assert r.status_code == 422


def test_debug_implied_skills(client):
    answers = base_answers(qualification="graduate", subject="commerce", english="high")
    d = client.post("/admin/api/recommend/debug", json={"answers": answers, "roleId": "data_entry"}, headers=H).json()["debug"]
    assert isinstance(d["held_skills"]["implied_rules"], list)
    assert d["answers"]["qualification"] == "graduate"


def test_audit_endpoint(client):
    client.patch("/admin/api/courses/pmgdisha", json={"total_hours": 21}, headers=H)
    rows = client.get("/admin/api/audit", params={"limit": 10}).json()
    assert rows[0]["action"] == "course.update" and rows[0]["username"] == USER and rows[0]["after"] == {"total_hours": 21.0}
    assert "login" in [r["action"] for r in rows]
    assert client.get("/admin/api/audit", params={"limit": 0}).status_code == 422
