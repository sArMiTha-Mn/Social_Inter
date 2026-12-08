"""Password hashing, JWT session tokens, and input validation helpers."""

from __future__ import annotations

import html
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.config import get_settings
from app.core.exceptions import AuthenticationError, ValidationError


_PASSWORD_HASHER = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,30}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).isoformat()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    validate_password_strength(password)
    return _PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """Check whether a stored Argon2id hash needs parameter upgrade."""
    return _PASSWORD_HASHER.check_needs_rehash(password_hash)


def validate_username(username: str) -> str:
    """Validate and normalize a username."""
    cleaned = username.strip().lower()
    if not _USERNAME_RE.match(cleaned):
        raise ValidationError(
            "Username must be 3-30 characters using only letters, numbers, '.', '_', or '-'."
        )
    return cleaned


def validate_email(email: str) -> str:
    """Validate and normalize an email address."""
    cleaned = email.strip().lower()
    if len(cleaned) > 120 or not _EMAIL_RE.match(cleaned):
        raise ValidationError("Please enter a valid email address.")
    return cleaned


def validate_password_strength(password: str) -> None:
    """Enforce baseline password complexity requirements."""
    if len(password) < 8:
        raise ValidationError("Password must be at least 8 characters long.")
    if len(password) > 128:
        raise ValidationError("Password must not exceed 128 characters.")
    has_letter = any(ch.isalpha() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    if not (has_letter and has_digit):
        raise ValidationError("Password must include at least one letter and one number.")


def sanitize_plain_text(value: str, max_length: int, allow_empty: bool = False) -> str:
    """Trim, strip null bytes, and validate length for plain-text fields."""
    cleaned = value.replace("\x00", "").strip()
    if not allow_empty and not cleaned:
        raise ValidationError("Text content cannot be empty.")
    if len(cleaned) > max_length:
        raise ValidationError(f"Text must not exceed {max_length} characters.")
    return cleaned


def escape_html_text(value: str) -> str:
    """Escape HTML special characters before rendering inside HTML templates."""
    return html.escape(value, quote=True)


def create_access_token(user_id: int, username: str) -> str:
    """Create a signed JWT bearer token for an authenticated user."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.jwt_expire_minutes)
    payload: Dict[str, Any] = {
        "sub": str(user_id),
        "username": username,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "type": "access",
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode and validate a signed JWT bearer token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "iat"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Session expired. Please sign in again.") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid authentication token.") from exc

    if payload.get("type") != "access":
        raise AuthenticationError("Invalid token type.")
    return payload
