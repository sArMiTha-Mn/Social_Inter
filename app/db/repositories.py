"""Parameterized async SQLite repositories for users, posts, comments, likes, and messages."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import aiosqlite

from app.core.security import utc_now_iso
from app.db.database import DatabaseManager


def _escape_like(query: str) -> str:
    """Escape SQLite LIKE wildcards so literal %, _, and \\ match literally."""
    escaped = query.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class UserRepository:
    """Data access layer for user accounts and profiles."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    async def create(
        self,
        *,
        username: str,
        email: str,
        password_hash: str,
        display_name: str,
        department: str,
        bio: str,
        avatar_color: str,
        public_key_b64: str,
        encrypted_private_key_b64: str,
        key_nonce_b64: str,
        key_salt_b64: str,
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        async with self.db.connection() as conn:
            cursor = await conn.execute(
                """
                INSERT INTO users (
                    username, email, password_hash, display_name, department, bio,
                    status_text, avatar_color, public_key_b64, encrypted_private_key_b64,
                    key_nonce_b64, key_salt_b64, created_at, updated_at, last_seen_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 'Available', ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    username,
                    email,
                    password_hash,
                    display_name,
                    department,
                    bio,
                    avatar_color,
                    public_key_b64,
                    encrypted_private_key_b64,
                    key_nonce_b64,
                    key_salt_b64,
                    now,
                    now,
                    now,
                ),
            )
            await conn.commit()
            user_id = cursor.lastrowid
        row = await self.get_by_id(user_id)
        assert row is not None
        return row

    async def get_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        async with self.db.connection() as conn:
            cursor = await conn.execute("SELECT * FROM users WHERE id = ?", (user_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def get_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        async with self.db.connection() as conn:
            cursor = await conn.execute(
                "SELECT * FROM users WHERE username = ?",
                (username.strip().lower(),),
            )
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def get_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        async with self.db.connection() as conn:
            cursor = await conn.execute(
                "SELECT * FROM users WHERE email = ?",
                (email.strip().lower(),),
            )
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def search_users(self, query: str = "", limit: int = 50) -> List[Dict[str, Any]]:
        cleaned = _escape_like(query)
        async with self.db.connection() as conn:
            if query.strip():
                cursor = await conn.execute(
                    """
                    SELECT * FROM users
                    WHERE username LIKE ? ESCAPE '\\'
                       OR display_name LIKE ? ESCAPE '\\'
                       OR department LIKE ? ESCAPE '\\'
                    ORDER BY display_name ASC
                    LIMIT ?
                    """,
                    (cleaned, cleaned, cleaned, limit),
                )
            else:
                cursor = await conn.execute(
                    "SELECT * FROM users ORDER BY display_name ASC LIMIT ?",
                    (limit,),
                )
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def update_profile(
        self,
        user_id: int,
        *,
        display_name: str,
        department: str,
        bio: str,
        status_text: str,
        avatar_color: str,
    ) -> Optional[Dict[str, Any]]:
        now = utc_now_iso()
        async with self.db.connection() as conn:
            await conn.execute(
                """
                UPDATE users
                SET display_name = ?, department = ?, bio = ?, status_text = ?,
                    avatar_color = ?, updated_at = ?, last_seen_at = ?
                WHERE id = ?
                """,
                (display_name, department, bio, status_text, avatar_color, now, now, user_id),
            )
            await conn.commit()
        return await self.get_by_id(user_id)

    async def update_password_and_key(
        self,
        user_id: int,
        *,
        password_hash: str,
        encrypted_private_key_b64: str,
        key_nonce_b64: str,
        key_salt_b64: str,
    ) -> None:
        now = utc_now_iso()
        async with self.db.connection() as conn:
            await conn.execute(
                """
                UPDATE users
                SET password_hash = ?, encrypted_private_key_b64 = ?,
                    key_nonce_b64 = ?, key_salt_b64 = ?, updated_at = ?
                WHERE id = ?
                """,
                (password_hash, encrypted_private_key_b64, key_nonce_b64, key_salt_b64, now, user_id),
            )
            await conn.commit()

    async def touch_last_seen(self, user_id: int) -> None:
        now = utc_now_iso()
        async with self.db.connection() as conn:
            await conn.execute(
                "UPDATE users SET last_seen_at = ? WHERE id = ?",
                (now, user_id),
            )
            await conn.commit()


class PostRepository:
    """Data access layer for posts, likes, and comments."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    async def create_post(self, author_id: int, content: str, category: str) -> Dict[str, Any]:
        now = utc_now_iso()
        async with self.db.connection() as conn:
            cursor = await conn.execute(
                """
                INSERT INTO posts (author_id, content, category, created_at, updated_at, is_edited)
                VALUES (?, ?, ?, ?, ?, 0)
                """,
                (author_id, content, category, now, now),
            )
            await conn.commit()
            post_id = cursor.lastrowid
        row = await self.get_post_by_id(post_id, viewer_id=author_id)
        assert row is not None
        return row

    async def get_post_by_id(self, post_id: int, viewer_id: int) -> Optional[Dict[str, Any]]:
        async with self.db.connection() as conn:
            cursor = await conn.execute(
                """
                SELECT
                    p.*,
                    u.username AS author_username,
                    u.display_name AS author_display_name,
                    u.department AS author_department,
                    u.avatar_color AS author_avatar_color,
                    (SELECT COUNT(*) FROM post_likes pl WHERE pl.post_id = p.id) AS like_count,
                    (SELECT COUNT(*) FROM comments c WHERE c.post_id = p.id) AS comment_count,
                    EXISTS(
                        SELECT 1 FROM post_likes pl2 WHERE pl2.post_id = p.id AND pl2.user_id = ?
                    ) AS liked_by_me
                FROM posts p
                JOIN users u ON u.id = p.author_id
                WHERE p.id = ?
                """,
                (viewer_id, post_id),
            )
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def list_posts_batch(
        self,
        *,
        viewer_id: int,
        limit: int = 10,
        cursor_id: Optional[int] = None,
        category: Optional[str] = None,
        search_query: Optional[str] = None,
        author_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Fetch a single paginated slice of posts ordered newest-first."""
        clauses: List[str] = []
        params: List[Any] = [viewer_id]

        if cursor_id is not None:
            clauses.append("p.id < ?")
            params.append(cursor_id)
        if category and category != "All":
            clauses.append("p.category = ?")
            params.append(category)
        if author_id is not None:
            clauses.append("p.author_id = ?")
            params.append(author_id)
        if search_query and search_query.strip():
            like_term = _escape_like(search_query)
            clauses.append(
                "(p.content LIKE ? ESCAPE '\\' OR u.display_name LIKE ? ESCAPE '\\' OR u.username LIKE ? ESCAPE '\\')"
            )
            params.extend([like_term, like_term, like_term])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)

        query_sql = f"""
            SELECT
                p.*,
                u.username AS author_username,
                u.display_name AS author_display_name,
                u.department AS author_department,
                u.avatar_color AS author_avatar_color,
                (SELECT COUNT(*) FROM post_likes pl WHERE pl.post_id = p.id) AS like_count,
                (SELECT COUNT(*) FROM comments c WHERE c.post_id = p.id) AS comment_count,
                EXISTS(
                    SELECT 1 FROM post_likes pl2 WHERE pl2.post_id = p.id AND pl2.user_id = ?
                ) AS liked_by_me
            FROM posts p
            JOIN users u ON u.id = p.author_id
            {where_sql}
            ORDER BY p.id DESC
            LIMIT ?
        """

        async with self.db.connection() as conn:
            cursor = await conn.execute(query_sql, params)
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def update_post(self, post_id: int, content: str, category: str, viewer_id: int) -> Optional[Dict[str, Any]]:
        now = utc_now_iso()
        async with self.db.connection() as conn:
            await conn.execute(
                """
                UPDATE posts
                SET content = ?, category = ?, updated_at = ?, is_edited = 1
                WHERE id = ?
                """,
                (content, category, now, post_id),
            )
            await conn.commit()
        return await self.get_post_by_id(post_id, viewer_id=viewer_id)

    async def delete_post(self, post_id: int) -> bool:
        async with self.db.connection() as conn:
            cursor = await conn.execute("DELETE FROM posts WHERE id = ?", (post_id,))
            await conn.commit()
            return cursor.rowcount > 0

    async def toggle_like(self, post_id: int, user_id: int) -> Dict[str, Any]:
        now = utc_now_iso()
        async with self.db.connection() as conn:
            cursor = await conn.execute(
                "SELECT 1 FROM post_likes WHERE post_id = ? AND user_id = ?",
                (post_id, user_id),
            )
            existing = await cursor.fetchone()
            if existing:
                await conn.execute(
                    "DELETE FROM post_likes WHERE post_id = ? AND user_id = ?",
                    (post_id, user_id),
                )
                liked = False
            else:
                await conn.execute(
                    "INSERT INTO post_likes (post_id, user_id, created_at) VALUES (?, ?, ?)",
                    (post_id, user_id, now),
                )
                liked = True
            await conn.commit()

            count_cursor = await conn.execute(
                "SELECT COUNT(*) AS cnt FROM post_likes WHERE post_id = ?",
                (post_id,),
            )
            count_row = await count_cursor.fetchone()
            like_count = int(count_row["cnt"]) if count_row else 0
        return {"post_id": post_id, "liked": liked, "like_count": like_count}

    async def create_comment(self, post_id: int, author_id: int, content: str) -> Dict[str, Any]:
        now = utc_now_iso()
        async with self.db.connection() as conn:
            cursor = await conn.execute(
                """
                INSERT INTO comments (post_id, author_id, content, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (post_id, author_id, content, now),
            )
            await conn.commit()
            comment_id = cursor.lastrowid
        row = await self.get_comment_by_id(comment_id)
        assert row is not None
        return row

    async def get_comment_by_id(self, comment_id: int) -> Optional[Dict[str, Any]]:
        async with self.db.connection() as conn:
            cursor = await conn.execute(
                """
                SELECT
                    c.*,
                    u.username AS author_username,
                    u.display_name AS author_display_name,
                    u.avatar_color AS author_avatar_color
                FROM comments c
                JOIN users u ON u.id = c.author_id
                WHERE c.id = ?
                """,
                (comment_id,),
            )
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def list_comments(self, post_id: int) -> List[Dict[str, Any]]:
        async with self.db.connection() as conn:
            cursor = await conn.execute(
                """
                SELECT
                    c.*,
                    u.username AS author_username,
                    u.display_name AS author_display_name,
                    u.avatar_color AS author_avatar_color
                FROM comments c
                JOIN users u ON u.id = c.author_id
                WHERE c.post_id = ?
                ORDER BY c.id ASC
                """,
                (post_id,),
            )
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def delete_comment(self, comment_id: int) -> bool:
        async with self.db.connection() as conn:
            cursor = await conn.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
            await conn.commit()
            return cursor.rowcount > 0


class MessageRepository:
    """Data access layer for E2EE private messages."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    async def create_message(
        self,
        *,
        sender_id: int,
        recipient_id: int,
        ephemeral_public_key_b64: str,
        ciphertext_b64: str,
        msg_nonce_b64: str,
        wrapped_key_recipient_b64: str,
        recipient_wrap_nonce_b64: str,
        wrapped_key_sender_b64: str,
        sender_wrap_nonce_b64: str,
        created_at: str,
    ) -> Dict[str, Any]:
        async with self.db.connection() as conn:
            cursor = await conn.execute(
                """
                INSERT INTO messages (
                    sender_id, recipient_id, ephemeral_public_key_b64, ciphertext_b64,
                    msg_nonce_b64, wrapped_key_recipient_b64, recipient_wrap_nonce_b64,
                    wrapped_key_sender_b64, sender_wrap_nonce_b64, is_read, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    sender_id,
                    recipient_id,
                    ephemeral_public_key_b64,
                    ciphertext_b64,
                    msg_nonce_b64,
                    wrapped_key_recipient_b64,
                    recipient_wrap_nonce_b64,
                    wrapped_key_sender_b64,
                    sender_wrap_nonce_b64,
                    created_at,
                ),
            )
            await conn.commit()
            msg_id = cursor.lastrowid
            row_cursor = await conn.execute("SELECT * FROM messages WHERE id = ?", (msg_id,))
            row = await row_cursor.fetchone()
            assert row is not None
            return dict(row)

    async def list_thread(self, user_id: int, peer_id: int, limit: int = 100) -> List[Dict[str, Any]]:
        async with self.db.connection() as conn:
            cursor = await conn.execute(
                """
                SELECT * FROM (
                    SELECT * FROM messages
                    WHERE (sender_id = ? AND recipient_id = ?)
                       OR (sender_id = ? AND recipient_id = ?)
                    ORDER BY id DESC
                    LIMIT ?
                ) sub
                ORDER BY id ASC
                """,
                (user_id, peer_id, peer_id, user_id, limit),
            )
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def mark_thread_read(self, viewer_id: int, peer_id: int) -> int:
        async with self.db.connection() as conn:
            cursor = await conn.execute(
                """
                UPDATE messages
                SET is_read = 1
                WHERE sender_id = ? AND recipient_id = ? AND is_read = 0
                """,
                (peer_id, viewer_id),
            )
            await conn.commit()
            return cursor.rowcount

    async def count_unread(self, user_id: int) -> int:
        async with self.db.connection() as conn:
            cursor = await conn.execute(
                "SELECT COUNT(*) AS cnt FROM messages WHERE recipient_id = ? AND is_read = 0",
                (user_id,),
            )
            row = await cursor.fetchone()
            return int(row["cnt"]) if row else 0

    async def list_conversations(self, user_id: int) -> List[Dict[str, Any]]:
        async with self.db.connection() as conn:
            cursor = await conn.execute(
                """
                SELECT
                    u.id AS peer_id,
                    u.username AS peer_username,
                    u.display_name AS peer_display_name,
                    u.department AS peer_department,
                    u.status_text AS peer_status_text,
                    u.avatar_color AS peer_avatar_color,
                    u.public_key_b64 AS peer_public_key_b64,
                    MAX(m.created_at) AS last_message_at,
                    SUM(
                        CASE WHEN m.sender_id = u.id AND m.recipient_id = ? AND m.is_read = 0 THEN 1 ELSE 0 END
                    ) AS unread_count
                FROM messages m
                JOIN users u ON u.id = CASE
                    WHEN m.sender_id = ? THEN m.recipient_id
                    ELSE m.sender_id
                END
                WHERE m.sender_id = ? OR m.recipient_id = ?
                GROUP BY u.id
                ORDER BY last_message_at DESC
                """,
                (user_id, user_id, user_id, user_id),
            )
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]
