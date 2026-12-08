"""Comment OOP domain class for post discussions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

from app.core.security import sanitize_plain_text
from app.models.base import BaseEntity


@dataclass
class Comment(BaseEntity):
    """Represents a user comment attached to a social post."""

    post_id: int
    author_id: int
    content: str
    author_username: str = ""
    author_display_name: str = ""
    author_avatar_color: str = "#2563EB"

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "Comment":
        """Instantiate a Comment domain object from a SQLite row."""
        return cls(
            id=int(row["id"]),
            post_id=int(row["post_id"]),
            author_id=int(row["author_id"]),
            content=row["content"],
            created_at=row["created_at"],
            author_username=row.get("author_username", ""),
            author_display_name=row.get("author_display_name", ""),
            author_avatar_color=row.get("author_avatar_color", "#2563EB"),
        )

    @staticmethod
    def validate_content(content: str) -> str:
        """Validate and normalize comment text."""
        return sanitize_plain_text(content, max_length=1000)

    def can_delete(self, user_id: int) -> bool:
        """Check whether the given user owns this comment."""
        return self.author_id == user_id
