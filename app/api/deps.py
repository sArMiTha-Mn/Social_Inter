"""FastAPI dependency providers for repositories, services, and JWT authentication."""

from __future__ import annotations

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions import AuthenticationError
from app.core.security import decode_access_token
from app.db.database import DatabaseManager
from app.db.repositories import MessageRepository, PostRepository, UserRepository
from app.models.user import User
from app.services.auth_service import AuthService
from app.services.feed_service import FeedService
from app.services.message_service import MessageService
from app.services.user_service import UserService


_BEARER_SCHEME = HTTPBearer(auto_error=False)


def get_db_manager(request: Request) -> DatabaseManager:
    """Retrieve the shared DatabaseManager stored on FastAPI app state."""
    return request.app.state.db_manager


def get_user_repo(db: DatabaseManager = Depends(get_db_manager)) -> UserRepository:
    return UserRepository(db)


def get_post_repo(db: DatabaseManager = Depends(get_db_manager)) -> PostRepository:
    return PostRepository(db)


def get_message_repo(db: DatabaseManager = Depends(get_db_manager)) -> MessageRepository:
    return MessageRepository(db)


def get_auth_service(user_repo: UserRepository = Depends(get_user_repo)) -> AuthService:
    return AuthService(user_repo)


def get_user_service(user_repo: UserRepository = Depends(get_user_repo)) -> UserService:
    return UserService(user_repo)


def get_feed_service(post_repo: PostRepository = Depends(get_post_repo)) -> FeedService:
    return FeedService(post_repo)


def get_message_service(
    message_repo: MessageRepository = Depends(get_message_repo),
    user_repo: UserRepository = Depends(get_user_repo),
) -> MessageService:
    return MessageService(message_repo, user_repo)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_BEARER_SCHEME),
    user_repo: UserRepository = Depends(get_user_repo),
) -> User:
    """Validate Bearer JWT token and resolve the authenticated User domain object."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Missing Bearer authentication token.")

    payload = decode_access_token(credentials.credentials)
    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError, TypeError) as exc:
        raise AuthenticationError("Malformed token subject.") from exc

    row = await user_repo.get_by_id(user_id)
    if row is None:
        raise AuthenticationError("User account not found.")

    await user_repo.touch_last_seen(user_id)
    return User.from_row(row)
