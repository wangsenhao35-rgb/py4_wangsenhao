"""Password hashing, credential validation and session helpers."""

import hashlib
import hmac
import os
import re
import secrets

from fastapi import HTTPException, Request

from .models import User

PBKDF2_ALGORITHM = "sha256"
PBKDF2_ITERATIONS = 200_000
SALT_BYTES = 16

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128

DEFAULT_SECRET_KEY = "dev-insecure-secret-key-change-me"
SECRET_KEY_ENV = "SECRET_KEY"


def get_secret_key() -> str:
    """Return the session signing key from SECRET_KEY (dev fallback if unset)."""
    return os.getenv(SECRET_KEY_ENV) or DEFAULT_SECRET_KEY


def using_default_secret_key() -> bool:
    return get_secret_key() == DEFAULT_SECRET_KEY


def hash_password(password: str) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 and a random salt."""
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        PBKDF2_ALGORITHM, password.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    return (
        f"pbkdf2_{PBKDF2_ALGORITHM}${PBKDF2_ITERATIONS}"
        f"${salt.hex()}${digest.hex()}"
    )


def verify_password(password: str, stored_hash: str) -> bool:
    """Check a password against a stored PBKDF2 hash in constant time."""
    try:
        scheme, iterations_text, salt_hex, digest_hex = stored_hash.split("$")
        if scheme != f"pbkdf2_{PBKDF2_ALGORITHM}":
            return False
        iterations = int(iterations_text)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, AttributeError):
        return False
    candidate = hashlib.pbkdf2_hmac(
        PBKDF2_ALGORITHM, password.encode("utf-8"), salt, iterations
    )
    return hmac.compare_digest(candidate, expected)


def validate_username(username: str) -> str | None:
    """Return an error message when the username is invalid, else None."""
    if not USERNAME_RE.fullmatch(username):
        return (
            "Username must be 3-32 characters and use only letters, digits, "
            "dot, dash or underscore."
        )
    return None


def validate_password(password: str) -> str | None:
    """Return an error message when the password is invalid, else None."""
    if len(password) < PASSWORD_MIN_LENGTH:
        return f"Password must be at least {PASSWORD_MIN_LENGTH} characters long."
    if len(password) > PASSWORD_MAX_LENGTH:
        return f"Password must be at most {PASSWORD_MAX_LENGTH} characters long."
    return None


def safe_next_url(target: str | None) -> str:
    """Only allow redirects to local absolute paths."""
    if not target or not target.startswith("/") or target.startswith("//"):
        return "/"
    return target


def current_user(request: Request) -> User:
    """Dependency for JSON API routes: return the logged-in user or 401."""
    user = getattr(request.state, "user", None)
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return user
