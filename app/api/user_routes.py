"""User profile and directory search REST API endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user, get_user_service
from app.models.schemas import ProfileUpdateRequest, UserPublicOut
from app.models.user import User
from app.services.user_service import UserService


router = APIRouter(prefix="/api/v1/users", tags=["Users"])


@router.get("", response_model=List[UserPublicOut])
async def search_users(
    q: str = Query(default="", max_length=60),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service),
) -> List[UserPublicOut]:
    """List or search registered IntraSocial users on the LAN."""
    users = await user_service.list_or_search(
        current_user=current_user,
        query=q,
        limit=limit,
    )
    return [UserPublicOut(**u) for u in users]


@router.get("/{user_id}", response_model=UserPublicOut)
async def get_user_profile(
    user_id: int,
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service),
) -> UserPublicOut:
    """Get a specific user's public profile and X25519 public key."""
    profile = await user_service.get_profile(current_user=current_user, user_id=user_id)
    return UserPublicOut(**profile)


@router.patch("/me", response_model=UserPublicOut)
async def update_my_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service),
) -> UserPublicOut:
    """Update the authenticated user's profile information."""
    updated = await user_service.update_my_profile(
        current_user=current_user,
        display_name=payload.display_name,
        department=payload.department,
        bio=payload.bio,
        status_text=payload.status_text,
        avatar_color=payload.avatar_color,
    )
    return UserPublicOut(**updated)
