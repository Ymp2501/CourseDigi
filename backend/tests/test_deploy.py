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
