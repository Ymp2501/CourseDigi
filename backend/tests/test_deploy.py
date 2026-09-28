"""Deployment helpers: hosted-MySQL URL handling, TLS args, admin bootstrap, admin UI mount."""
from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from coursedigi_backend.config import mysql_connect_args, normalise_database_url


def test_aiven_style_uri_becomes_pymysql_utf8mb4():
    url = normalise_database_url("mysql://avnadmin:s3cret@db-x.aivencloud.com:12345/defaultdb?ssl-mode=REQUIRED")
    assert url.startswith("mysql+pymysql://avnadmin:s3cret@db-x.aivencloud.com:12345/defaultdb?")
    assert "ssl-mode" not in url and "charset=utf8mb4" in url


def test_existing_urls_unchanged():
    assert normalise_database_url("sqlite:///x.db") == "sqlite:///x.db"
    u = "mysql+pymysql://u:p@h:3306/db?charset=utf8mb4"
    assert normalise_database_url(u) == u


def test_tls_ca_from_env_text(monkeypatch):
    monkeypatch.delenv("DATABASE_SSL_CA", raising=False)
    monkeypatch.setenv("DATABASE_SSL_CA_PEM", "-----BEGIN CERTIFICATE-----\\nABC\\n-----END CERTIFICATE-----")
    args = mysql_connect_args()
    assert args["ssl"]["check_hostname"] is True
    assert Path(args["ssl"]["ca"]).read_text().splitlines()[1] == "ABC"  # escaped newlines restored


def test_no_tls_by_default(monkeypatch):
    monkeypatch.delenv("DATABASE_SSL_CA", raising=False)
    monkeypatch.delenv("DATABASE_SSL_CA_PEM", raising=False)
    assert mysql_connect_args() == {}


def test_bootstrap_creates_once_and_never_resets(monkeypatch, tmp_path):
    from coursedigi_backend.cli import app

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'boot.db'}")
    r = CliRunner()
    assert r.invoke(app, ["db", "upgrade"]).exit_code == 0
    monkeypatch.delenv("ADMIN_BOOTSTRAP_PASSWORD", raising=False)
    assert "skipped" in r.invoke(app, ["admin", "bootstrap"]).output
    monkeypatch.setenv("ADMIN_BOOTSTRAP_USERNAME", "bootadmin")
    monkeypatch.setenv("ADMIN_BOOTSTRAP_PASSWORD", "long-enough-test-pass-1")
    out = r.invoke(app, ["admin", "bootstrap"])
    assert out.exit_code == 0 and "created" in out.output
    monkeypatch.setenv("ADMIN_BOOTSTRAP_PASSWORD", "a-different-password-22")
    out = r.invoke(app, ["admin", "bootstrap"])
    assert out.exit_code == 0 and "already exists" in out.output


def test_admin_ui_mounted_same_origin(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from coursedigi_backend.api.app import create_app
    from coursedigi_backend.db import make_engine, make_sessionmaker
    from coursedigi_backend.models import Base

    (tmp_path / "index.html").write_text("<title>CourseDigi Admin</title>")
    monkeypatch.setenv("ADMIN_STATIC_DIR", str(tmp_path))
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    c = TestClient(create_app(session_factory=make_sessionmaker(engine)))
    assert "CourseDigi Admin" in c.get("/admin/").text
    assert c.get("/admin", follow_redirects=False).status_code in (301, 302, 307, 308)
    assert c.get("/admin/api/me").status_code == 401  # the API still wins over the static mount


def test_admin_can_be_switched_off(monkeypatch):
    from fastapi.testclient import TestClient

    from coursedigi_backend.api.app import create_app
    from coursedigi_backend.db import make_engine, make_sessionmaker
    from coursedigi_backend.models import Base

    monkeypatch.setenv("ADMIN_ENABLED", "false")
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    c = TestClient(create_app(session_factory=make_sessionmaker(engine)))
    assert c.get("/admin/api/me").status_code == 404
    assert c.post("/admin/api/login", json={"username": "x", "password": "y"}, headers={"X-CourseDigi-Admin": "1"}).status_code == 404
    assert c.get("/health").status_code in (200, 503)


def test_admin_overrides_file_has_top_precedence(tmp_path):
    from coursedigi_backend.config import curated_files

    for name in ("courses_web.yaml", "courses.yaml", "admin_overrides.yaml", "a_extra.yaml"):
        (tmp_path / name).write_text("version: 1\ncourses: []\n")
    assert [p.name for p in curated_files(tmp_path)] == ["admin_overrides.yaml", "courses.yaml", "a_extra.yaml", "courses_web.yaml"]


def test_publish_then_fresh_load_serves_the_edit(tmp_path, monkeypatch):
    """Laptop: edit a course in admin -> publish -> the file alone (fresh DB, as on Render) carries the edit."""
    import shutil

    import yaml

    from coursedigi_backend.admin.courses import publish_overrides
    from coursedigi_backend.db import make_engine, make_sessionmaker
    from coursedigi_backend.loader import load_all
    from coursedigi_backend.models import Base, Course, CourseOverride

    from conftest import fixture_paths

    src = fixture_paths()
    curated = tmp_path / "curated"
    shutil.copytree(src.curated if src.curated.is_dir() else src.curated.parent, curated)
    paths = fixture_paths(curated=curated)

    def fresh():
        e = make_engine("sqlite://")
        Base.metadata.create_all(e)
        return make_sessionmaker(e)

    f = fresh()
    with f() as s:
        load_all(s, paths)
        s.commit()
        course = s.query(Course).order_by(Course.id).first()
        cid = course.id
        s.add(CourseOverride(course_id=cid, fields={"total_hours": 7.5, "notes": "edited in admin"}, updated_by="t"))
        s.commit()
        load_all(s, paths)  # overrides are applied on load
        s.commit()
        assert s.get(Course, cid).total_hours == 7.5
        target, n = publish_overrides(s, curated)
    assert target.name == "admin_overrides.yaml" and n == 1
    assert yaml.safe_load(target.read_text())["courses"][0]["id"] == cid

    f2 = fresh()  # "Render": empty database, only the files
    with f2() as s:
        load_all(s, paths)
        s.commit()
        assert s.get(Course, cid).total_hours == 7.5
        assert s.query(CourseOverride).count() == 0


def test_cors_origins_tolerate_trailing_slash(monkeypatch):
    from coursedigi_backend.config import cors_origins

    monkeypatch.setenv("CORS_ORIGINS", " https://coursedigi.vercel.app/ ,http://localhost:5173")
    assert cors_origins() == ["https://coursedigi.vercel.app", "http://localhost:5173"]
    monkeypatch.setenv("CORS_ORIGINS", '"https://CourseDigi.vercel.app/start"\n')
    assert cors_origins() == ["https://coursedigi.vercel.app"]


def test_job_listings_export_ships_in_the_container():
    """deploy/Dockerfile copies scraper/exports (so job_listings.csv + job_post_counts.csv) and points the loader at it; the file is
    not git-ignored (Render builds from the repo)."""
    import shutil
    import subprocess

    root = Path(__file__).resolve().parents[2]
    docker = (root / "deploy/Dockerfile").read_text(encoding="utf-8")
    assert "COPY scraper/exports /app/scraper/exports" in docker
    assert "COURSEDIGI_EXPORTS_DIR=/app/scraper/exports" in docker
    if shutil.which("git") and (root / ".git").exists():
        for name in ("job_listings.csv", "job_post_counts.csv"):
            r = subprocess.run(["git", "check-ignore", "-q", f"scraper/exports/{name}"], cwd=root)
            assert r.returncode == 1, f"scraper/exports/{name} is git-ignored"
