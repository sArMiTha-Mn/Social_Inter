"""Integration tests for registration, login, JWT protection, profiles, and user search."""

from __future__ import annotations

import httpx
import pytest


async def register_user(
    client: httpx.AsyncClient,
    username: str,
    email: str,
    password: str = "SecretPass123",
    display_name: str = "Test User",
    department: str = "Engineering",
) -> dict:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "username": username,
            "email": email,
            "password": password,
            "display_name": display_name,
            "department": department,
            "bio": "LAN team member",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.mark.asyncio
async def test_register_login_and_duplicate_conflict(api_client: httpx.AsyncClient) -> None:
    reg = await register_user(api_client, "alice.dev", "alice@lan.local", display_name="Alice Dev")
    assert reg["user"]["username"] == "alice.dev"
    assert "access_token" in reg

    # Duplicate username rejected
    dup = await api_client.post(
        "/api/v1/auth/register",
        json={
            "username": "alice.dev",
            "email": "alice2@lan.local",
            "password": "SecretPass123",
            "display_name": "Alice 2",
        },
    )
    assert dup.status_code == 409

    # Login succeeds with correct password and fails with wrong password
    bad_login = await api_client.post(
        "/api/v1/auth/login",
        json={"username": "alice.dev", "password": "WrongPassword1"},
    )
    assert bad_login.status_code == 401

    good_login = await api_client.post(
        "/api/v1/auth/login",
        json={"username": "alice.dev", "password": "SecretPass123"},
    )
    assert good_login.status_code == 200
    assert good_login.json()["user"]["id"] == reg["user"]["id"]


@pytest.mark.asyncio
async def test_protected_endpoints_require_valid_jwt_and_profile_edit(api_client: httpx.AsyncClient) -> None:
    unauth = await api_client.get("/api/v1/auth/me")
    assert unauth.status_code == 401

    bad_token = await api_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-real-jwt"},
    )
    assert bad_token.status_code == 401

    reg = await register_user(api_client, "bob.ops", "bob@lan.local", display_name="Bob Ops", department="Ops")
    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    updated = await api_client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={
            "display_name": "Robert Ops",
            "department": "Infrastructure",
            "bio": "Managing LAN switches",
            "status_text": "Deep Work",
            "avatar_color": "#0D9488",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["display_name"] == "Robert Ops"
    assert updated.json()["department"] == "Infrastructure"

    search = await api_client.get("/api/v1/users", headers=headers, params={"q": "Infrastructure"})
    assert search.status_code == 200
    assert len(search.json()) == 1
    assert search.json()[0]["username"] == "bob.ops"

    # SQL LIKE wildcard characters must not match unrelated records
    wildcard_search = await api_client.get("/api/v1/users", headers=headers, params={"q": "%%%"})
    assert wildcard_search.status_code == 200
    assert len(wildcard_search.json()) == 0
