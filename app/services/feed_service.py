"""Social feed, post, like, and comment service featuring generator-based batch loading."""

from __future__ import annotations

from typing import Any, AsyncGenerator, Dict, List, Optional

from app.core.decorators import rate_limit, require_auth, require_ownership
from app.core.exceptions import NotFoundError
from app.db.repositories import PostRepository
from app.models.comment import Comment
from app.models.post import Post
from app.models.user import User


class FeedService:
    """Manages social posts, likes, comments, and batched generator feed streaming."""

    def __init__(self, post_repo: PostRepository) -> None:
        self.post_repo = post_repo

    @require_auth
    async def iter_feed_batches(
        self,
        *,
        current_user: User,
        batch_size: int = 10,
        cursor_id: Optional[int] = None,
        category: Optional[str] = None,
        search_query: Optional[str] = None,
        author_id: Optional[int] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Async generator yielding feed posts in bounded batches instead of loading everything."""
        safe_batch = min(max(batch_size, 1), 50)
        next_cursor = cursor_id

        while True:
            # Fetch batch_size + 1 to detect whether more pages exist without a COUNT(*) scan
            rows = await self.post_repo.list_posts_batch(
                viewer_id=current_user.id,
                limit=safe_batch + 1,
                cursor_id=next_cursor,
                category=category,
                search_query=search_query,
                author_id=author_id,
            )
            if not rows:
                break

            has_more = len(rows) > safe_batch
            slice_rows = rows[:safe_batch]
            posts = [Post.from_row(r).to_dict() for r in slice_rows]
            next_cursor = posts[-1]["id"] if has_more and posts else None

            yield {
                "items": posts,
                "next_cursor": next_cursor,
                "has_more": has_more,
            }

            if not has_more:
                break

    @require_auth
    async def get_feed_page(
        self,
        *,
        current_user: User,
        batch_size: int = 10,
        cursor_id: Optional[int] = None,
        category: Optional[str] = None,
        search_query: Optional[str] = None,
        author_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Return the next single batch yielded by the feed generator."""
        gen = self.iter_feed_batches(
            current_user=current_user,
            batch_size=batch_size,
            cursor_id=cursor_id,
            category=category,
            search_query=search_query,
            author_id=author_id,
        )
        try:
            batch = await gen.__anext__()
        except StopAsyncIteration:
            batch = {"items": [], "next_cursor": None, "has_more": False}
        finally:
            await gen.aclose()
        return batch

    @require_auth
    @rate_limit(max_calls=20, period_seconds=60, scope="create_post")
    async def create_post(
        self,
        *,
        current_user: User,
        content: str,
        category: str = "General",
    ) -> Dict[str, Any]:
        """Validate and create a new social post."""
        validated = Post.validate_content_and_category(content, category)
        row = await self.post_repo.create_post(
            author_id=current_user.id,
            content=validated["content"],
            category=validated["category"],
        )
        return Post.from_row(row).to_dict()

    @require_auth
    async def get_post(self, *, current_user: User, post_id: int) -> Post:
        """Load a Post OOP instance or raise NotFoundError."""
        row = await self.post_repo.get_post_by_id(post_id, viewer_id=current_user.id)
        if row is None:
            raise NotFoundError("Post not found.")
        return Post.from_row(row)

    @require_auth
    @require_ownership(owner_field="author_id")
    async def _apply_post_update(
        self,
        *,
        current_user: User,
        post: Post,
        content: str,
        category: str,
    ) -> Dict[str, Any]:
        validated = Post.validate_content_and_category(content, category)
        row = await self.post_repo.update_post(
            post.id,
            content=validated["content"],
            category=validated["category"],
            viewer_id=current_user.id,
        )
        if row is None:
            raise NotFoundError("Post not found.")
        return Post.from_row(row).to_dict()

    @require_auth
    async def update_post(
        self,
        *,
        current_user: User,
        post_id: int,
        content: str,
        category: str,
    ) -> Dict[str, Any]:
        """Load post and update it after enforcing ownership via @require_ownership."""
        post = await self.get_post(current_user=current_user, post_id=post_id)
        return await self._apply_post_update(
            current_user=current_user,
            post=post,
            content=content,
            category=category,
        )

    @require_auth
    @require_ownership(owner_field="author_id")
    async def _apply_post_delete(self, *, current_user: User, post: Post) -> None:
        deleted = await self.post_repo.delete_post(post.id)
        if not deleted:
            raise NotFoundError("Post not found.")

    @require_auth
    async def delete_post(self, *, current_user: User, post_id: int) -> None:
        """Load post and delete it after enforcing ownership via @require_ownership."""
        post = await self.get_post(current_user=current_user, post_id=post_id)
        await self._apply_post_delete(current_user=current_user, post=post)

    @require_auth
    async def toggle_like(self, *, current_user: User, post_id: int) -> Dict[str, Any]:
        """Toggle like status on an existing post."""
        await self.get_post(current_user=current_user, post_id=post_id)
        return await self.post_repo.toggle_like(post_id, current_user.id)

    @require_auth
    async def list_comments(self, *, current_user: User, post_id: int) -> List[Dict[str, Any]]:
        """List all comments for a given post."""
        await self.get_post(current_user=current_user, post_id=post_id)
        rows = await self.post_repo.list_comments(post_id)
        return [Comment.from_row(r).to_dict() for r in rows]

    @require_auth
    @rate_limit(max_calls=30, period_seconds=60, scope="create_comment")
    async def add_comment(
        self,
        *,
        current_user: User,
        post_id: int,
        content: str,
    ) -> Dict[str, Any]:
        """Add a validated comment to a post."""
        await self.get_post(current_user=current_user, post_id=post_id)
        clean_content = Comment.validate_content(content)
        row = await self.post_repo.create_comment(post_id, current_user.id, clean_content)
        return Comment.from_row(row).to_dict()

    @require_auth
    @require_ownership(owner_field="author_id")
    async def _apply_comment_delete(self, *, current_user: User, comment: Comment) -> None:
        deleted = await self.post_repo.delete_comment(comment.id)
        if not deleted:
            raise NotFoundError("Comment not found.")

    @require_auth
    async def delete_comment(self, *, current_user: User, comment_id: int) -> None:
        """Delete a comment owned by the authenticated user."""
        row = await self.post_repo.get_comment_by_id(comment_id)
        if row is None:
            raise NotFoundError("Comment not found.")
        comment = Comment.from_row(row)
        await self._apply_comment_delete(current_user=current_user, comment=comment)
