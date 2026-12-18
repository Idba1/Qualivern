"""Local authentication primitives. Rate limits are for a single API process."""

from collections import deque
from contextlib import contextmanager
from hashlib import sha256
from hmac import digest
from secrets import token_urlsafe
from threading import BoundedSemaphore, Lock
from time import monotonic

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type
from email_validator import validate_email

from app.core import Problem, settings


_hasher = PasswordHasher(type=Type.ID, memory_cost=65536, time_cost=3, parallelism=4)
_dummy = _hasher.hash(token_urlsafe(32))
_slots = BoundedSemaphore(4)


def normalize_email(value: str) -> str:
    return validate_email(value, check_deliverability=False).normalized.casefold()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, encoded: str | None) -> bool:
    try:
        return _hasher.verify(encoded or _dummy, password) and bool(encoded)
    except (InvalidHashError, VerificationError):
        return False


def needs_rehash(encoded: str) -> bool:
    return _hasher.check_needs_rehash(encoded)


def fingerprint(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def sign(purpose: str, value: str) -> str:
    key = settings().secret
    if not key:
        raise Problem(503, "auth_unavailable")
    return digest(key, f"{purpose}:{value}".encode(), "sha256").hex()


def _limited() -> Problem:
    return Problem(429, "rate_limited", headers={"Retry-After": "60"})


class LoginLimits:
    """Bound password work and count pending/failed attempts, never raw identifiers."""

    def __init__(self):
        self._lock = Lock()
        self._buckets: dict[str, deque[float]] = {}

    def _reserve(self, keys: dict[str, int]) -> float:
        with self._lock:
            now = monotonic()
            for key, attempts in list(self._buckets.items()):
                while attempts and attempts[0] <= now - 60:
                    attempts.popleft()
                if not attempts:
                    del self._buckets[key]
            if len(self._buckets) + len(keys) > 4096:
                raise _limited()
            if any(len(self._buckets.get(key, ())) >= limit for key, limit in keys.items()):
                raise _limited()
            for key in keys:
                self._buckets.setdefault(key, deque()).append(now)
            return now

    def challenge(self, source: str) -> None:
        self._reserve({f"challenge:{fingerprint(source)}": 60})

    @contextmanager
    def verification(self, source: str, email: str):
        if not _slots.acquire(blocking=False):
            raise _limited()
        try:
            keys = {f"source:{fingerprint(source)}": 30, f"email:{fingerprint(email)}": 5}
            reservation = self._reserve(keys)
            yield
            # A verified password consumes no failure allowance.
            with self._lock:
                for key in keys:
                    attempts = self._buckets.get(key)
                    if attempts and reservation in attempts:
                        attempts.remove(reservation)
        finally:
            _slots.release()
