"""User OOP domain class for accounts, profiles, and public projections."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Dict

from app.core.security import sanitize_plain_text, validate_email, validate_username
from app.models.base import BaseEntity


_AVATAR_PALETTE = [
    "#2563EB",
    "#0D9488",
    "#4F46E5",
    "#DB2777",
    "#D97706",
    "#059669",
    "#7C3AED",
    "#0284C7",
]


def pick_avatar_color(username: str) -> str:
    """Deterministically pick an accessible brand accent color from username."""
    digest = hashlib.sha256(username.encode("utf-8")).digest()
    return _AVATAR_PALETTE[digest[0] % len(_AVATAR_PALETTE)]


@dataclass
class User(BaseEntity):
    """Represents a registered IntraSocial user and their profile metadata."""

    username: str
    email: str
    display_name: str
    department: str
    bio: str
    status_text: str
    avatar_color: str
    public_key_b64: str
    updated_at: str
    last_seen_at: str

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "User":
        """Instantiate a User domain object from a SQLite row dictionary."""
        return cls(
            id=int(row["id"]),
            username=row["username"],
            email=row["email"],
            display_name=row["display_name"],
            department=row.get("department", ""),
            bio=row.get("bio", ""),
            status_text=row.get("status_text", "Available"),
            avatar_color=row["avatar_color"],
            public_key_b64=row["public_key_b64"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            last_seen_at=row["last_seen_at"],
        )

    @staticmethod
    def validate_registration_fields(
        username: str,
        email: str,
        display_name: str,
        department: str = "",
        bio: str = "",
    ) -> Dict[str, str]:
        """Validate and sanitize profile fields during account registration."""
        clean_username = validate_username(username)
        clean_email = validate_email(email)
        clean_display = sanitize_plain_text(display_name, max_length=60)
        clean_dept = sanitize_plain_text(department, max_length=60, allow_empty=True)
        clean_bio = sanitize_plain_text(bio, max_length=300, allow_empty=True)
        return {
            "username": clean_username,
            "email": clean_email,
            "display_name": clean_display,
            "department": clean_dept,
            "bio": clean_bio,
            "avatar_color": pick_avatar_color(clean_username),
        }

    def initials(self) -> str:
        """Compute 1-2 character avatar initials from display_name or username."""
        parts = [p for p in self.display_name.split() if p]
        if len(parts) >= 2:
            return (parts[0][0] + parts[1][0]).upper()
        if parts:
            return parts[0][:2].upper()
        return self.username[:2].upper()

    def to_public_dict(self) -> Dict[str, Any]:
        """Return safe user projection excluding sensitive key-wrapping blobs."""
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "display_name": self.display_name,
            "department": self.department,
            "bio": self.bio,
            "status_text": self.status_text,
            "avatar_color": self.avatar_color,
            "initials": self.initials(),
            "public_key_b64": self.public_key_b64,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_seen_at": self.last_seen_at,
        }
