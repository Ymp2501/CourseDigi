"""Password hashing (stdlib scrypt), session tokens, login throttling.

Hash format: ``scrypt$<n>$<r>$<p>$<salt_b64>$<hash_b64>`` (16-byte random salt, 64-byte key).
Only sha256(token) of a session token is ever stored.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import threading
import time
from collections import deque

SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
SALT_BYTES = 16
KEY_BYTES = 64
MIN_PASSWORD_LENGTH = 12
_MAXMEM = 64 * 1024 * 1024


def _b64(b: bytes) -> str:
    return base64.b64encode(b).decode("ascii")


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int, dklen: int) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=dklen, maxmem=_MAXMEM)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(SALT_BYTES)
    key = _scrypt(password, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P, KEY_BYTES)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${_b64(salt)}${_b64(key)}"


def verify_password(password: str, encoded: str) -> bool:
    """Constant-time check. Malformed hashes (or absurd parameters) never verify."""
    try:
        algo, n_s, r_s, p_s, salt_b64, key_b64 = encoded.split("$")
        n, r, p = int(n_s), int(r_s), int(p_s)
        if algo != "scrypt" or n < 2 or n > 2**20 or n & (n - 1) or not 1 <= r <= 32 or not 1 <= p <= 16:
            return False
        salt = base64.b64decode(salt_b64, validate=True)
        expected = base64.b64decode(key_b64, validate=True)
    except (ValueError, TypeError):
        return False
    if not expected:
        return False
    got = _scrypt(password, salt, n, r, p, len(expected))
    return hmac.compare_digest(got, expected)


_dummy: dict[str, str] = {}


def dummy_verify(password: str) -> None:
    """Spend the same time as a real check when the username does not exist (no user enumeration)."""
    if "h" not in _dummy:
        _dummy["h"] = hash_password(secrets.token_urlsafe(16))
    verify_password(password, _dummy["h"])


def password_problems(password: str) -> list[str]:
    """Blocking problems (the CLI refuses the password)."""
    if len(password) < MIN_PASSWORD_LENGTH:
        return [f"password must be at least {MIN_PASSWORD_LENGTH} characters"]
    return []


def password_warnings(password: str, username: str) -> list[str]:
    """Non-blocking strength warnings."""
    low = password.lower()
    out = []
    if username and username.lower() in low:
        out.append("the password contains the username")
    if "coursedigi" in low:
        out.append('the password contains "coursedigi"')
    if len(set(password)) < 6:
        out.append("the password uses very few different characters")
    return out


def new_token() -> str:
    return secrets.token_urlsafe(32)  # 32 random bytes


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class RateLimiter:
    """In-memory sliding window per key (e.g. client IP). Per process: with several workers each has
    its own window, so the effective limit is workers x max_attempts."""

    def __init__(self, max_attempts: int, window_seconds: float, clock=time.monotonic):
        self.max_attempts, self.window, self.clock = max_attempts, window_seconds, clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        q = self._hits.setdefault(key, deque())
        while q and q[0] <= now - self.window:
            q.popleft()
        return q

    def allow(self, key: str) -> bool:
        """Record one attempt; False when the key is over the limit (the attempt is not recorded)."""
        with self._lock:
            now = self.clock()
            q = self._prune(key, now)
            if len(q) >= self.max_attempts:
                return False
            q.append(now)
            if len(self._hits) > 10_000:  # bound memory: drop idle keys
                for k in [k for k, v in self._hits.items() if not v]:
                    del self._hits[k]
            return True

    def retry_after(self, key: str) -> int:
        with self._lock:
            q = self._prune(key, self.clock())
            return max(1, int(q[0] + self.window - self.clock())) if q else 0
