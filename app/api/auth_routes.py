"""Authentication and password/key management REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status

from app.api.deps import get_auth_service, get_current_user
from app.models.schemas import (
    AuthResponse,
    LoginRequest,
    PasswordChangeRequest,
    RegisterRequest,
    UserPublicOut,
)
from app.models.user import User
from app.services.auth_service import AuthService


router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthResponse:
    """Register a new LAN user with Argon2id password hashing and X25519 key generation."""
    result = await auth_service.register(
        username=payload.username,
        email=payload.email,
        password=payload.password,
        display_name=payload.display_name,
        department=payload.department,
        bio=payload.bio,
    )
    return AuthResponse(**result)


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthResponse:
    """Authenticate user credentials and return JWT + encrypted X25519 key bundle."""
    result = await auth_service.login(
        username=payload.username,
        password=payload.password,
    )
    return AuthResponse(**result)


@router.get("/me", response_model=UserPublicOut)
async def get_me(current_user: User = Depends(get_current_user)) -> UserPublicOut:
    """Return the currently authenticated user's profile."""
    return UserPublicOut(**current_user.to_public_dict())


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    payload: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
) -> None:
    """Change password and re-wrap the user's E2EE private key."""
    await auth_service.change_password(
        current_user=current_user,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )
