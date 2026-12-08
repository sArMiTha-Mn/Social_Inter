"""Social feed, posts, likes, and comments REST API endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_user, get_feed_service
from app.models.schemas import (
    CommentCreateRequest,
    CommentOut,
    FeedPageOut,
    LikeToggleOut,
    PostCreateRequest,
    PostOut,
    PostUpdateRequest,
)
from app.models.user import User
from app.services.feed_service import FeedService


router = APIRouter(prefix="/api/v1/posts", tags=["Posts & Feed"])


@router.get("", response_model=FeedPageOut)
async def get_feed(
    batch_size: int = Query(default=10, ge=1, le=50),
    cursor_id: Optional[int] = Query(default=None, gt=0),
    category: Optional[str] = Query(default=None, max_length=30),
    q: Optional[str] = Query(default=None, max_length=80),
    author_id: Optional[int] = Query(default=None, gt=0),
    current_user: User = Depends(get_current_user),
    feed_service: FeedService = Depends(get_feed_service),
) -> FeedPageOut:
    """Fetch a single paginated feed batch powered by the backend feed generator."""
    batch = await feed_service.get_feed_page(
        current_user=current_user,
        batch_size=batch_size,
        cursor_id=cursor_id,
        category=category,
        search_query=q,
        author_id=author_id,
    )
    return FeedPageOut(**batch)


@router.post("", response_model=PostOut, status_code=status.HTTP_201_CREATED)
async def create_post(
    payload: PostCreateRequest,
    current_user: User = Depends(get_current_user),
    feed_service: FeedService = Depends(get_feed_service),
) -> PostOut:
    """Create a new post on the internal feed."""
    created = await feed_service.create_post(
        current_user=current_user,
        content=payload.content,
        category=payload.category,
    )
    return PostOut(**created)


@router.patch("/{post_id}", response_model=PostOut)
async def update_post(
    post_id: int,
    payload: PostUpdateRequest,
    current_user: User = Depends(get_current_user),
    feed_service: FeedService = Depends(get_feed_service),
) -> PostOut:
    """Edit an existing post (restricted to its author)."""
    updated = await feed_service.update_post(
        current_user=current_user,
        post_id=post_id,
        content=payload.content,
        category=payload.category,
    )
    return PostOut(**updated)


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(
    post_id: int,
    current_user: User = Depends(get_current_user),
    feed_service: FeedService = Depends(get_feed_service),
) -> None:
    """Delete an existing post (restricted to its author)."""
    await feed_service.delete_post(current_user=current_user, post_id=post_id)


@router.post("/{post_id}/like", response_model=LikeToggleOut)
async def toggle_like(
    post_id: int,
    current_user: User = Depends(get_current_user),
    feed_service: FeedService = Depends(get_feed_service),
) -> LikeToggleOut:
    """Toggle like/unlike on a post."""
    result = await feed_service.toggle_like(current_user=current_user, post_id=post_id)
    return LikeToggleOut(**result)


@router.get("/{post_id}/comments", response_model=List[CommentOut])
async def list_comments(
    post_id: int,
    current_user: User = Depends(get_current_user),
    feed_service: FeedService = Depends(get_feed_service),
) -> List[CommentOut]:
    """List all comments on a post."""
    comments = await feed_service.list_comments(current_user=current_user, post_id=post_id)
    return [CommentOut(**c) for c in comments]


@router.post("/{post_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
async def add_comment(
    post_id: int,
    payload: CommentCreateRequest,
    current_user: User = Depends(get_current_user),
    feed_service: FeedService = Depends(get_feed_service),
) -> CommentOut:
    """Add a new comment to a post."""
    comment = await feed_service.add_comment(
        current_user=current_user,
        post_id=post_id,
        content=payload.content,
    )
    return CommentOut(**comment)


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_comment(
    comment_id: int,
    current_user: User = Depends(get_current_user),
    feed_service: FeedService = Depends(get_feed_service),
) -> None:
    """Delete a comment (restricted to its author)."""
    await feed_service.delete_comment(current_user=current_user, comment_id=comment_id)
