"""Post OOP domain class for creating, editing, validating, and authorizing posts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

from app.core.exceptions import ValidationError
from app.core.security import sanitize_plain_text
from app.models.base import BaseEntity


ALLOWED_CATEGORIES = (
    "General",
    "Announcement",
    "Engineering",
    "Help Wanted",
    "Team Update",
    "Social",
)


@dataclass
class Post(BaseEntity):
    """Represents a social feed post created by an internal user."""

    author_id: int
    content: str
    category: str
    updated_at: str
    is_edited: bool
    author_username: str = ""
    author_display_name: str = ""
    author_department: str = ""
    author_avatar_color: str = "#2563EB"
    like_count: int = 0
    comment_count: int = 0
    liked_by_me: bool = False

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "Post":
        """Instantiate a Post domain object from a joined SQLite row."""
        return cls(
            id=int(row["id"]),
            author_id=int(row["author_id"]),
            content=row["content"],
            category=row.get("category", "General"),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            is_edited=bool(row.get("is_edited", 0)),
            author_username=row.get("author_username", ""),
            author_display_name=row.get("author_display_name", ""),
            author_department=row.get("author_department", ""),
            author_avatar_color=row.get("author_avatar_color", "#2563EB"),
            like_count=int(row.get("like_count", 0)),
            comment_count=int(row.get("comment_count", 0)),
            liked_by_me=bool(row.get("liked_by_me", 0)),
        )

    @staticmethod
    def validate_content_and_category(content: str, category: str = "General") -> Dict[str, str]:
        """Validate post body and category against business constraints."""
        clean_content = sanitize_plain_text(content, max_length=2000)
        clean_category = category.strip() or "General"
        if clean_category not in ALLOWED_CATEGORIES:
            raise ValidationError(
                f"Invalid category '{clean_category}'. Allowed: {', '.join(ALLOWED_CATEGORIES)}."
            )
        return {"content": clean_content, "category": clean_category}

    def can_modify(self, user_id: int) -> bool:
        """Check whether the given user owns this post."""
        return self.author_id == user_id

    def apply_edit(self, new_content: str, new_category: str, updated_at: str) -> None:
        """Mutate post state after validating edited fields."""
        validated = self.validate_content_and_category(new_content, new_category)
        self.content = validated["content"]
        self.category = validated["category"]
        self.updated_at = updated_at
        self.is_edited = True
