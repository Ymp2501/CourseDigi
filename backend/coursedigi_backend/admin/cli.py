"""`coursedigi-backend admin ...`: manage admin accounts. Passwords are only ever read from an
interactive prompt (getpass, asked twice) or, for automation, from an environment variable named with
--password-env. There is deliberately no --password flag (it would end up in shell history / ps)."""
from __future__ import annotations

import datetime as dt
import getpass
import os
from typing import Callable, Optional

import typer
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from .. import models as m
from .security import hash_password, password_problems, password_warnings

admin_app = typer.Typer(help="Admin accounts for the admin web app (admin/).", no_args_is_help=True)

_factory: dict[str, Callable[[], sessionmaker[Session]]] = {}


def bind(factory: Callable[[], sessionmaker[Session]]) -> None:
    _factory["f"] = factory


def _session() -> Session:
    return _factory["f"]()()


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)


def _read_password(username: str, env: Optional[str]) -> str:
    if env:
        pw = os.environ.get(env)
        if pw is None or pw == "":
            typer.echo(f"error: environment variable {env} is not set or empty", err=True)
            raise typer.Exit(2)
    else:
        pw = getpass.getpass(f"New password for {username}: ")
        again = getpass.getpass("Repeat the password: ")
        if pw != again:
            typer.echo("error: the passwords do not match", err=True)
            raise typer.Exit(2)
    problems = password_problems(pw)
    if problems:
        typer.echo("error: " + "; ".join(problems), err=True)
        raise typer.Exit(2)
    for w in password_warnings(pw, username):
        typer.echo(f"warning: weak password: {w}. Consider a longer passphrase.", err=True)
    return pw


def _find(s: Session, username: str) -> m.AdminUser | None:
    return s.scalar(select(m.AdminUser).where(func.lower(m.AdminUser.username) == username.strip().lower()))


UserOpt = typer.Option(..., "--username", "-u", help="Admin username (case-insensitive when signing in).")
EnvOpt = typer.Option(None, "--password-env", metavar="VAR", help="Read the password from this environment variable instead of prompting (automation).")


@admin_app.command("create-user")
def create_user(username: str = UserOpt, password_env: Optional[str] = EnvOpt) -> None:
    """Create an admin account. Prompts for the password twice (min 12 characters)."""
    username = username.strip()
    if not username or len(username) > 191:
        typer.echo("error: username must be 1-191 characters", err=True)
        raise typer.Exit(2)
    with _session() as s:
        if _find(s, username) is not None:
            typer.echo(f"error: admin user {username!r} already exists (use set-password)", err=True)
            raise typer.Exit(1)
    pw = _read_password(username, password_env)
    with _session() as s:
        u = m.AdminUser(username=username, password_hash=hash_password(pw), created_at=_now(), failed_attempts=0)
        s.add(u)
        s.flush()
        s.add(m.AdminAudit(admin_id=None, action="user.create", entity="admin_user", entity_id=username, at=_now(), after={"via": "cli"}))
        s.commit()
    typer.echo(f"admin user {username!r} created")


@admin_app.command("bootstrap")
def bootstrap() -> None:
    """Create the first admin from ADMIN_BOOTSTRAP_USERNAME / ADMIN_BOOTSTRAP_PASSWORD if that user
    does not exist yet. For hosts without a shell (e.g. Render free): set both as secret env vars,
    deploy once, then delete ADMIN_BOOTSTRAP_PASSWORD. Never changes an existing user's password."""
    username = os.environ.get("ADMIN_BOOTSTRAP_USERNAME", "").strip()
    if not username or not os.environ.get("ADMIN_BOOTSTRAP_PASSWORD"):
        typer.echo("admin bootstrap: ADMIN_BOOTSTRAP_USERNAME/PASSWORD not set - skipped")
        return
    with _session() as s:
        if _find(s, username) is not None:
            typer.echo(f"admin bootstrap: {username!r} already exists - nothing to do "
                       "(you can now remove ADMIN_BOOTSTRAP_PASSWORD from the environment)")
            return
    pw = _read_password(username, "ADMIN_BOOTSTRAP_PASSWORD")
    with _session() as s:
        s.add(m.AdminUser(username=username, password_hash=hash_password(pw), created_at=_now(), failed_attempts=0))
        s.flush()
        s.add(m.AdminAudit(admin_id=None, action="user.create", entity="admin_user", entity_id=username, at=_now(), after={"via": "bootstrap"}))
        s.commit()
    typer.echo(f"admin bootstrap: created {username!r}. Remove ADMIN_BOOTSTRAP_PASSWORD from the environment now.")


@admin_app.command("publish")
def publish() -> None:
    """Write your admin course edits to shared/curated/admin_overrides.yaml. Then commit + push it
    and the live site picks the edits up on its next deploy."""
    from ..config import DataPaths
    from .courses import publish_overrides

    cur = DataPaths().curated
    with _session() as s:
        target, n = publish_overrides(s, cur if cur.is_dir() else cur.parent)
    typer.echo(f"wrote {n} edited course(s) to {target}")
    typer.echo("next: git add shared/curated/admin_overrides.yaml && git commit -m 'Course edits' && git push")


@admin_app.command("set-password")
def set_password(username: str = UserOpt, password_env: Optional[str] = EnvOpt) -> None:
    """Change an admin's password, clear any lockout and sign out all their sessions."""
    with _session() as s:
        u = _find(s, username)
        if u is None:
            typer.echo(f"error: no admin user {username!r}", err=True)
            raise typer.Exit(1)
        name = u.username
    pw = _read_password(name, password_env)
    with _session() as s:
        u = _find(s, name)
        assert u is not None
        u.password_hash = hash_password(pw)
        u.failed_attempts = 0
        u.locked_until = None
        n = s.execute(delete(m.AdminSession).where(m.AdminSession.admin_id == u.id)).rowcount
        s.add(m.AdminAudit(admin_id=u.id, action="user.set_password", entity="admin_user", entity_id=name, at=_now(), after={"via": "cli"}))
        s.commit()
    typer.echo(f"password changed for {name!r}; {n} session(s) signed out")


@admin_app.command("list-users")
def list_users() -> None:
    """List admin accounts (never shows password hashes)."""
    with _session() as s:
        now = _now()
        users = list(s.scalars(select(m.AdminUser).order_by(m.AdminUser.username)))
        if not users:
            typer.echo("no admin users (create one with: coursedigi-backend admin create-user --username NAME)")
            return
        for u in users:
            live = s.scalar(select(func.count()).select_from(m.AdminSession).where(m.AdminSession.admin_id == u.id, m.AdminSession.expires_at > now)) or 0
            locked = f" LOCKED until {u.locked_until:%Y-%m-%d %H:%M} UTC" if u.locked_until and u.locked_until > now else ""
            last = f"{u.last_login_at:%Y-%m-%d %H:%M} UTC" if u.last_login_at else "never"
            typer.echo(f"{u.username:<24} created {u.created_at:%Y-%m-%d}  last login {last}  sessions {live}{locked}")


@admin_app.command("revoke-sessions")
def revoke_sessions(username: str = UserOpt) -> None:
    """Sign an admin out everywhere (deletes all their sessions)."""
    with _session() as s:
        u = _find(s, username)
        if u is None:
            typer.echo(f"error: no admin user {username!r}", err=True)
            raise typer.Exit(1)
        n = s.execute(delete(m.AdminSession).where(m.AdminSession.admin_id == u.id)).rowcount
        s.add(m.AdminAudit(admin_id=u.id, action="user.revoke_sessions", entity="admin_user", entity_id=u.username, at=_now(), after={"sessions": n}))
        s.commit()
    typer.echo(f"{n} session(s) revoked for {u.username!r}")


@admin_app.command("unlock")
def unlock(username: str = UserOpt) -> None:
    """Clear a lockout after too many wrong passwords."""
    with _session() as s:
        u = _find(s, username)
        if u is None:
            typer.echo(f"error: no admin user {username!r}", err=True)
            raise typer.Exit(1)
        u.failed_attempts = 0
        u.locked_until = None
        s.commit()
    typer.echo(f"{username!r} unlocked")
