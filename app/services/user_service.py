"""User profile and directory discovery service."""

from __future__ import annotations

from typing import Any, Dict, List

from app.core.decorators import require_auth
from app.core.exceptions import NotFoundError
from app.core.security import sanitize_plain_text
from app.db.repositories import UserRepository
from app.models.user import User


class UserService:
    """Handles user search, discovery, and profile editing."""

    def __init__(self, user_repo: UserRepository) -> None:
        self.user_repo = user_repo

    @require_auth
    async def list_or_search(
        self,
        *,
        current_user: User,
        query: str = "",
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Search registered users by name, username, or department."""
        rows = await self.user_repo.search_users(query=query, limit=min(max(limit, 1), 100))
        return [User.from_row(r).to_public_dict() for r in rows]

    @require_auth
    async def get_profile(self, *, current_user: User, user_id: int) -> Dict[str, Any]:
        """Fetch public profile for a given user ID."""
        row = await self.user_repo.get_by_id(user_id)
        if row is None:
            raise NotFoundError("User not found.")
        return User.from_row(row).to_public_dict()

    @require_auth
    async def update_my_profile(
        self,
        *,
        current_user: User,
        display_name: str,
        department: str,
        bio: str,
        status_text: str,
        avatar_color: str,
    ) -> Dict[str, Any]:
        """Update the authenticated user's profile fields."""
        clean_display = sanitize_plain_text(display_name, max_length=60)
        clean_dept = sanitize_plain_text(department, max_length=60, allow_empty=True)
        clean_bio = sanitize_plain_text(bio, max_length=300, allow_empty=True)
        clean_status = sanitize_plain_text(status_text, max_length=40, allow_empty=True) or "Available"

        row = await self.user_repo.update_profile(
            current_user.id,
            display_name=clean_display,
            department=clean_dept,
            bio=clean_bio,
            status_text=clean_status,
            avatar_color=avatar_color,
        )
        if row is None:
            raise NotFoundError("User account no longer exists.")
        return User.from_row(row).to_public_dict()
