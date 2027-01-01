"""Password hashing, input validation, export sanitising and outbound URL checks."""
import hashlib
import hmac
import ipaddress
import re
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

ROLES = ("admin", "analyst", "viewer")
WRITE_ROLES = ("admin", "analyst")

# Argon2id with the OWASP minimum profile (19 MiB, 2 passes), sized for small hosting tiers.
_hasher = PasswordHasher(time_cost=2, memory_cost=19_456, parallelism=1)

USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9_.\-]{2,31}$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9\-]{1,63}(\.[A-Za-z0-9\-]{1,63})+$")
CUSTOMER_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.@:\-]{0,63}$")
PASSWORD_MIN, PASSWORD_MAX = 8, 128
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")


@dataclass(frozen=True)
class User:
    id: int
    username: str
    display_name: str
    email: str
    role: str
    session_version: int
    backend: str  # "postgres" or "sqlite": ids are only meaningful inside the database that issued them

    @property
    def can_write(self) -> bool:
        return self.role in WRITE_ROLES


class PermissionDenied(Exception):
    pass


class BackendChanged(Exception):
    """The database switched (cloud <-> local fallback) after this user signed in."""


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    if stored_hash.startswith("$argon2"):
        try:
            return _hasher.verify(stored_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False
    # Accounts created before Argon2: "salt$pbkdf2_sha256_hex". Upgraded on next successful sign-in.
    salt, sep, digest = stored_hash.partition("$")
    if not sep:
        return False
    computed = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return hmac.compare_digest(computed, digest)


def needs_rehash(stored_hash: str) -> bool:
    return not stored_hash.startswith("$argon2") or _hasher.check_needs_rehash(stored_hash)


# Verified against when a username does not exist, so response time does not reveal which accounts exist.
DUMMY_HASH = hash_password("not-a-real-password")


def password_problem(password: str) -> str | None:
    if len(password) < PASSWORD_MIN:
        return f"Password must be at least {PASSWORD_MIN} characters."
    if len(password) > PASSWORD_MAX:
        return f"Password must be at most {PASSWORD_MAX} characters."
    return None


def clean_text(value: str, max_len: int) -> str:
    return "".join(ch for ch in str(value) if ch.isprintable()).strip()[:max_len]


def clean_display_name(value: str) -> str | None:
    """Display names are copied into outgoing email, so links are refused."""
    name = clean_text(value, 60)
    lowered = name.lower()
    if "://" in lowered or "www." in lowered or "<" in name or ">" in name:
        return None
    return name


def neutralize_formula(value):
    """Stop spreadsheet apps from executing a text cell as a formula (CSV injection)."""
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def sanitize_for_export(df):
    safe = df.copy()
    for col in safe.columns:
        if safe[col].dtype.kind not in "biufcmM":
            safe[col] = safe[col].map(neutralize_formula)
    safe.columns = [neutralize_formula(str(c)) for c in safe.columns]
    return safe


def is_public_ip(value: str | None) -> bool:
    try:
        return ipaddress.ip_address(value or "").is_global
    except ValueError:
        return False


def is_safe_webhook_url(url: str, allowed_hosts: list[str]) -> bool:
    """HTTPS only, allow-listed host, and every resolved address must be public (SSRF defence)."""
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        if parts.scheme != "https" or parts.username or parts.password or host not in allowed_hosts:
            return False
        infos = socket.getaddrinfo(host, parts.port or 443, proto=socket.IPPROTO_TCP)
    except (OSError, ValueError):
        return False
    return bool(infos) and all(is_public_ip(info[4][0]) for info in infos)


def is_allowed_api_url(url: str) -> bool:
    """The scoring API address is operator config: plain HTTP is accepted for this machine only."""
    parts = urlsplit(url)
    if parts.username or parts.password or not parts.hostname:
        return False
    if parts.scheme == "https":
        return True
    return parts.scheme == "http" and parts.hostname in {"localhost", "127.0.0.1", "::1"}
