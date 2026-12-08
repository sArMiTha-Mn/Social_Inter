"""Pytest fixtures providing isolated temporary SQLite databases and async API clients."""

from __future__ import annotations

from pathlib import Path
from typing import AsyncIterator

import httpx
import pytest
import pytest_asyncio

from app.core.decorators import clear_rate_limits
from app.main import create_app


@pytest.fixture(autouse=True)
def reset_rate_limiter() -> None:
    """Reset in-memory rate limits before each test."""
    clear_rate_limits()


@pytest_asyncio.fixture
async def api_client(tmp_path: Path) -> AsyncIterator[httpx.AsyncClient]:
    """Create a FastAPI app backed by a temporary SQLite DB and yield an AsyncClient."""
    db_file = tmp_path / "test_intrasocial.db"
    app = create_app(db_path=db_file)
    await app.state.db_manager.initialize()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
