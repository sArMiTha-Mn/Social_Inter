"""Tests for frontend async client, concurrent dashboard snapshot, and generator feed loader."""

from __future__ import annotations

import httpx
import pytest

from app.core.crypto_e2e import unlock_private_key_b64
from app.models.message import Message
from frontend.api_client import IntraSocialClient


@pytest.mark.asyncio
async def test_frontend_client_concurrent_snapshot_and_generator_and_e2ee(
    api_client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify IntraSocialClient methods end-to-end against the FastAPI ASGI app."""

    # Route IntraSocialClient._request through the test ASGI client so no external socket is required
    async def mocked_request(self, method, path, *, token=None, json_body=None, params=None):
        headers = self._headers(token)
        resp = await api_client.request(method, path, headers=headers, json=json_body, params=params)
        if resp.status_code >= 400:
            raise AssertionError(f"Unexpected status {resp.status_code}: {resp.text}")
        if resp.status_code == 204 or not resp.content:
            return None
        return resp.json()

    monkeypatch.setattr(IntraSocialClient, "_request", mocked_request)
    client = IntraSocialClient(base_url="http://testserver")

    alice = await client.register(
        username="ui_alice",
        email="uialice@lan.local",
        password="Password123",
        display_name="UI Alice",
        department="Product",
        bio="Frontend test",
    )
    bob = await client.register(
        username="ui_bob",
        email="uibob@lan.local",
        password="Password456",
        display_name="UI Bob",
        department="Design",
        bio="Design test",
    )

    alice_token = alice["access_token"]
    bob_token = bob["access_token"]

    # Create 4 posts and verify batched retrieval + concurrent dashboard snapshot
    for i in range(4):
        await client.create_post(alice_token, content=f"Frontend post {i + 1}", category="General")

    me, unread, users = await client.fetch_dashboard_snapshot(alice_token)
    assert me["username"] == "ui_alice"
    assert unread == 0
    assert len(users) == 2

    page1 = await client.get_feed_page(alice_token, batch_size=2)
    assert len(page1["items"]) == 2
    assert page1["has_more"] is True
    page2 = await client.get_feed_page(alice_token, batch_size=2, cursor_id=page1["next_cursor"])
    assert len(page2["items"]) == 2
    assert page2["has_more"] is False

    # Alice sends an E2EE message to Bob via IntraSocialClient.send_e2ee_message
    await client.send_e2ee_message(
        alice_token,
        sender_id=alice["user"]["id"],
        sender_public_key_b64=alice["user"]["public_key_b64"],
        recipient_id=bob["user"]["id"],
        recipient_public_key_b64=bob["user"]["public_key_b64"],
        plaintext="Hello Bob from Streamlit client!",
    )

    bob_priv = unlock_private_key_b64(
        "Password456",
        bob["key_bundle"]["encrypted_private_key_b64"],
        bob["key_bundle"]["key_nonce_b64"],
        bob["key_bundle"]["key_salt_b64"],
    )
    thread = await client.get_thread(bob_token, peer_id=alice["user"]["id"])
    assert len(thread) == 1
    assert (
        Message.from_row(thread[0]).decrypt_for(bob["user"]["id"], bob_priv)
        == "Hello Bob from Streamlit client!"
    )

    # Password change preserves ability to decrypt old message
    await client.change_password(
        bob_token,
        current_password="Password456",
        new_password="NewPassword789",
    )
    bob_relogin = await client.login(username="ui_bob", password="NewPassword789")
    bob_priv_after = unlock_private_key_b64(
        "NewPassword789",
        bob_relogin["key_bundle"]["encrypted_private_key_b64"],
        bob_relogin["key_bundle"]["key_nonce_b64"],
        bob_relogin["key_bundle"]["key_salt_b64"],
    )
    assert (
        Message.from_row(thread[0]).decrypt_for(bob["user"]["id"], bob_priv_after)
        == "Hello Bob from Streamlit client!"
    )
