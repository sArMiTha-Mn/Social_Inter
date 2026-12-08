"""Reusable Python decorators for authentication, ownership authorization, and rate limiting."""

from __future__ import annotations

import functools
import inspect
import time
from collections import defaultdict, deque
from typing import Any, Callable, Deque, Dict, Tuple

from app.core.exceptions import AuthenticationError, AuthorizationError, RateLimitError


_RATE_LIMIT_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)


def require_auth(func: Callable[..., Any]) -> Callable[..., Any]:
    """Ensure an authenticated `current_user` is present before executing a service method."""

    @functools.wraps(func)
    async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
        current_user = kwargs.get("current_user")
        if current_user is None or getattr(current_user, "id", None) is None:
            raise AuthenticationError("Authentication required to perform this action.")
        return await func(*args, **kwargs)

    @functools.wraps(func)
    def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
        current_user = kwargs.get("current_user")
        if current_user is None or getattr(current_user, "id", None) is None:
            raise AuthenticationError("Authentication required to perform this action.")
        return func(*args, **kwargs)

    return async_wrapper if inspect.iscoroutinefunction(func) else sync_wrapper


def require_ownership(owner_field: str = "author_id") -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Restrict modification/deletion to the resource owner.

    Expects the wrapped async service method to accept `current_user` and `resource`
    (or `post` / `comment`) keyword arguments or have the owner check enforced on `target`.
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            current_user = kwargs.get("current_user")
            if current_user is None:
                raise AuthenticationError("Authentication required.")

            target = kwargs.get("resource") or kwargs.get("post") or kwargs.get("comment")
            if target is None:
                raise AuthorizationError("Target resource required for ownership check.")
            owner_id = (
                target.get(owner_field)
                if isinstance(target, dict)
                else getattr(target, owner_field, None)
            )
            if owner_id != current_user.id:
                raise AuthorizationError("You do not have permission to modify this item.")
            return await func(*args, **kwargs)

        return wrapper

    return decorator


def rate_limit(max_calls: int, period_seconds: int, scope: str = "default") -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Simple sliding-window in-memory rate limiter decorator for async actions."""

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            current_user = kwargs.get("current_user")
            raw_username = str(kwargs.get("username", "global")).strip().lower() or "global"
            actor_key = (
                f"user:{current_user.id}"
                if current_user is not None
                else f"anon:{raw_username}"
            )
            bucket_key = f"{scope}:{actor_key}"
            now = time.monotonic()

            if len(_RATE_LIMIT_BUCKETS) > 1000:
                stale_keys = [
                    k for k, b in _RATE_LIMIT_BUCKETS.items()
                    if not b or (now - b[-1]) > period_seconds
                ]
                for k in stale_keys:
                    del _RATE_LIMIT_BUCKETS[k]

            bucket = _RATE_LIMIT_BUCKETS[bucket_key]

            while bucket and (now - bucket[0]) > period_seconds:
                bucket.popleft()

            if len(bucket) >= max_calls:
                raise RateLimitError(
                    f"Too many requests for {scope}. Please wait a moment and try again."
                )

            bucket.append(now)
            return await func(*args, **kwargs)

        return wrapper

    return decorator


def ui_login_required(render_unauthenticated: Callable[..., Any]) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Streamlit UI decorator that blocks protected views when user is not logged in."""

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            import streamlit as st

            if not st.session_state.get("access_token") or not st.session_state.get("current_user"):
                return render_unauthenticated()
            return func(*args, **kwargs)

        return wrapper

    return decorator


def clear_rate_limits() -> None:
    """Clear in-memory rate limit buckets (used in test isolation)."""
    _RATE_LIMIT_BUCKETS.clear()
