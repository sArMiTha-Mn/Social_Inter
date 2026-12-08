"""Async REST API client for the Streamlit frontend using httpx and asyncio."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Coroutine, Dict, Generator, List, Optional, Tuple, TypeVar

import httpx

from app.config import get_settings
from app.core.security import utc_now_iso
from app.models.message import Message


T = TypeVar("T")
_EXECUTOR = ThreadPoolExecutor(max_workers=4)


def run_async(coro: Coroutine[Any, Any, T]) -> T:
    """Safely execute an async coroutine from Streamlit's synchronous execution model."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    return _EXECUTOR.submit(asyncio.run, coro).result()


class ApiError(Exception):
    """Raised when the FastAPI backend returns an error or is unreachable."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class IntraSocialClient:
    """Async httpx client for communicating with the IntraSocial REST API."""

    def __init__(self, base_url: Optional[str] = None) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.api_base_url).rstrip("/")
        if settings.tls_enabled and settings.resolved_cert_path.exists():
            self.verify: bool | str = str(settings.resolved_cert_path)
        else:
            self.verify = True

    def _headers(self, token: Optional[str]) -> Dict[str, str]:
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    async def _request(
        self,
        method: str,
        path: str,
        *,
        token: Optional[str] = None,
        json_body: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Any:
        url = f"{self.base_url}{path}"
        try:
            async with httpx.AsyncClient(verify=self.verify, timeout=15.0, trust_env=False) as client:
                response = await client.request(
                    method,
                    url,
                    headers=self._headers(token),
                    json=json_body,
                    params=params,
                )
        except httpx.RequestError as exc:
            raise ApiError(
                f"Cannot reach IntraSocial API at {self.base_url}. Ensure the backend server is running.",
                status_code=503,
            ) from exc

        if response.status_code >= 400:
            detail = "Request failed."
            try:
                payload = response.json()
                raw_detail = payload.get("detail", detail)
                if isinstance(raw_detail, list) and raw_detail:
                    detail = str(raw_detail[0].get("msg", detail))
                else:
                    detail = str(raw_detail)
            except ValueError:
                detail = response.text or detail
            raise ApiError(detail, status_code=response.status_code)

        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    # --- Auth ---

    async def register(
        self,
        *,
        username: str,
        email: str,
        password: str,
        display_name: str,
        department: str,
        bio: str,
    ) -> Dict[str, Any]:
        return await self._request(
            "POST",
            "/api/v1/auth/register",
            json_body={
                "username": username,
                "email": email,
                "password": password,
                "display_name": display_name,
                "department": department,
                "bio": bio,
            },
        )

    async def login(self, *, username: str, password: str) -> Dict[str, Any]:
        return await self._request(
            "POST",
            "/api/v1/auth/login",
            json_body={"username": username, "password": password},
        )

    async def get_me(self, token: str) -> Dict[str, Any]:
        return await self._request("GET", "/api/v1/auth/me", token=token)

    async def change_password(
        self,
        token: str,
        *,
        current_password: str,
        new_password: str,
    ) -> None:
        await self._request(
            "POST",
            "/api/v1/auth/change-password",
            token=token,
            json_body={
                "current_password": current_password,
                "new_password": new_password,
            },
        )

    # --- Users ---

    async def search_users(self, token: str, query: str = "", limit: int = 50) -> List[Dict[str, Any]]:
        return await self._request(
            "GET",
            "/api/v1/users",
            token=token,
            params={"q": query, "limit": limit},
        )

    async def get_user(self, token: str, user_id: int) -> Dict[str, Any]:
        return await self._request("GET", f"/api/v1/users/{user_id}", token=token)

    async def update_my_profile(
        self,
        token: str,
        *,
        display_name: str,
        department: str,
        bio: str,
        status_text: str,
        avatar_color: str,
    ) -> Dict[str, Any]:
        return await self._request(
            "PATCH",
            "/api/v1/users/me",
            token=token,
            json_body={
                "display_name": display_name,
                "department": department,
                "bio": bio,
                "status_text": status_text,
                "avatar_color": avatar_color,
            },
        )

    # --- Posts & Feed ---

    async def get_feed_page(
        self,
        token: str,
        *,
        batch_size: int = 10,
        cursor_id: Optional[int] = None,
        category: Optional[str] = None,
        search_query: Optional[str] = None,
        author_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        params: Dict[str, Any] = {"batch_size": batch_size}
        if cursor_id is not None:
            params["cursor_id"] = cursor_id
        if category and category != "All":
            params["category"] = category
        if search_query:
            params["q"] = search_query
        if author_id is not None:
            params["author_id"] = author_id
        return await self._request("GET", "/api/v1/posts", token=token, params=params)

    def iter_feed_batches(
        self,
        token: str,
        *,
        batch_size: int = 10,
        start_cursor: Optional[int] = None,
        category: Optional[str] = None,
        search_query: Optional[str] = None,
        author_id: Optional[int] = None,
    ) -> Generator[Dict[str, Any], None, None]:
        """Generator yielding paginated feed slices lazily on demand from the REST API."""
        cursor = start_cursor
        while True:
            page = run_async(
                self.get_feed_page(
                    token,
                    batch_size=batch_size,
                    cursor_id=cursor,
                    category=category,
                    search_query=search_query,
                    author_id=author_id,
                )
            )
            yield page
            if not page.get("has_more") or not page.get("next_cursor"):
                break
            cursor = page["next_cursor"]

    async def create_post(self, token: str, *, content: str, category: str) -> Dict[str, Any]:
        return await self._request(
            "POST",
            "/api/v1/posts",
            token=token,
            json_body={"content": content, "category": category},
        )

    async def update_post(self, token: str, *, post_id: int, content: str, category: str) -> Dict[str, Any]:
        return await self._request(
            "PATCH",
            f"/api/v1/posts/{post_id}",
            token=token,
            json_body={"content": content, "category": category},
        )

    async def delete_post(self, token: str, *, post_id: int) -> None:
        await self._request("DELETE", f"/api/v1/posts/{post_id}", token=token)

    async def toggle_like(self, token: str, *, post_id: int) -> Dict[str, Any]:
        return await self._request("POST", f"/api/v1/posts/{post_id}/like", token=token)

    async def list_comments(self, token: str, *, post_id: int) -> List[Dict[str, Any]]:
        return await self._request("GET", f"/api/v1/posts/{post_id}/comments", token=token)

    async def add_comment(self, token: str, *, post_id: int, content: str) -> Dict[str, Any]:
        return await self._request(
            "POST",
            f"/api/v1/posts/{post_id}/comments",
            token=token,
            json_body={"content": content},
        )

    async def delete_comment(self, token: str, *, comment_id: int) -> None:
        await self._request("DELETE", f"/api/v1/posts/comments/{comment_id}", token=token)

    # --- E2EE Private Messaging ---

    async def get_unread_count(self, token: str) -> int:
        res = await self._request("GET", "/api/v1/messages/unread-count", token=token)
        return int(res.get("unread_count", 0))

    async def list_conversations(self, token: str) -> List[Dict[str, Any]]:
        return await self._request("GET", "/api/v1/messages/conversations", token=token)

    async def get_thread(self, token: str, peer_id: int, limit: int = 100) -> List[Dict[str, Any]]:
        return await self._request(
            "GET",
            f"/api/v1/messages/thread/{peer_id}",
            token=token,
            params={"limit": limit},
        )

    async def send_e2ee_message(
        self,
        token: str,
        *,
        sender_id: int,
        sender_public_key_b64: str,
        recipient_id: int,
        recipient_public_key_b64: str,
        plaintext: str,
    ) -> Dict[str, Any]:
        """Encrypt message end-to-end before sending ciphertext envelope to the REST API."""
        created_at = utc_now_iso()
        encrypted = Message.build_encrypted(
            plaintext=plaintext,
            sender_id=sender_id,
            recipient_id=recipient_id,
            created_at=created_at,
            sender_public_key_b64=sender_public_key_b64,
            recipient_public_key_b64=recipient_public_key_b64,
        )
        return await self._request(
            "POST",
            "/api/v1/messages",
            token=token,
            json_body={
                "recipient_id": recipient_id,
                "ephemeral_public_key_b64": encrypted.ephemeral_public_key_b64,
                "ciphertext_b64": encrypted.ciphertext_b64,
                "msg_nonce_b64": encrypted.msg_nonce_b64,
                "wrapped_key_recipient_b64": encrypted.wrapped_key_recipient_b64,
                "recipient_wrap_nonce_b64": encrypted.recipient_wrap_nonce_b64,
                "wrapped_key_sender_b64": encrypted.wrapped_key_sender_b64,
                "sender_wrap_nonce_b64": encrypted.sender_wrap_nonce_b64,
                "created_at": created_at,
            },
        )

    # --- Concurrent Dashboard Snapshot ---

    async def fetch_dashboard_snapshot(self, token: str) -> Tuple[Dict[str, Any], int, List[Dict[str, Any]]]:
        """Concurrently fetch current user profile, unread count, and LAN user directory."""
        me, unread, users = await asyncio.gather(
            self.get_me(token),
            self.get_unread_count(token),
            self.search_users(token, limit=50),
        )
        return me, unread, users
