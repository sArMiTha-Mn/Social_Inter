"""Integration tests for E2EE private messaging across API and SQLite persistence."""

from __future__ import annotations

import aiosqlite
import httpx
import pytest

from app.core.crypto_e2e import unlock_private_key_b64
from app.core.security import utc_now_iso
from app.models.message import Message
from tests.test_auth_and_access import register_user


@pytest.mark.asyncio
async def test_e2ee_private_messaging_zero_plaintext_in_db(api_client: httpx.AsyncClient, tmp_path) -> None:
    alice = await register_user(api_client, "alice_msg", "am@lan.local", password="AlicePass1!", display_name="Alice")
    bob = await register_user(api_client, "bob_msg", "bm@lan.local", password="BobPass2@", display_name="Bob")

    alice_headers = {"Authorization": f"Bearer {alice['access_token']}"}
    bob_headers = {"Authorization": f"Bearer {bob['access_token']}"}

    alice_priv = unlock_private_key_b64(
        "AlicePass1!",
        alice["key_bundle"]["encrypted_private_key_b64"],
        alice["key_bundle"]["key_nonce_b64"],
        alice["key_bundle"]["key_salt_b64"],
    )
    bob_priv = unlock_private_key_b64(
        "BobPass2@",
        bob["key_bundle"]["encrypted_private_key_b64"],
        bob["key_bundle"]["key_nonce_b64"],
        bob["key_bundle"]["key_salt_b64"],
    )

    secret_msg = "LAN Wi-Fi rotation key is 9981-ALPHA"
    created_at = utc_now_iso()
    encrypted = Message.build_encrypted(
        plaintext=secret_msg,
        sender_id=alice["user"]["id"],
        recipient_id=bob["user"]["id"],
        created_at=created_at,
        sender_public_key_b64=alice["user"]["public_key_b64"],
        recipient_public_key_b64=bob["user"]["public_key_b64"],
    )

    send_resp = await api_client.post(
        "/api/v1/messages",
        headers=alice_headers,
        json={
            "recipient_id": bob["user"]["id"],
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
    assert send_resp.status_code == 201

    # Verify DB stores zero plaintext
    db_file = tmp_path / "test_intrasocial.db"
    async with aiosqlite.connect(str(db_file)) as conn:
        cur = await conn.execute("SELECT ciphertext_b64 FROM messages")
        rows = await cur.fetchall()
        assert len(rows) == 1
        assert secret_msg not in rows[0][0]

    # Bob sees 1 unread message
    unread_before = await api_client.get("/api/v1/messages/unread-count", headers=bob_headers)
    assert unread_before.json()["unread_count"] == 1

    # Bob reads and decrypts thread
    thread_resp = await api_client.get(
        f"/api/v1/messages/thread/{alice['user']['id']}",
        headers=bob_headers,
    )
    assert thread_resp.status_code == 200
    bob_msgs = thread_resp.json()
    assert len(bob_msgs) == 1
    assert Message.from_row(bob_msgs[0]).decrypt_for(bob["user"]["id"], bob_priv) == secret_msg

    # Unread count resets to 0 after reading
    unread_after = await api_client.get("/api/v1/messages/unread-count", headers=bob_headers)
    assert unread_after.json()["unread_count"] == 0

    # Alice can also decrypt her own sent message
    alice_thread = await api_client.get(
        f"/api/v1/messages/thread/{bob['user']['id']}",
        headers=alice_headers,
    )
    assert Message.from_row(alice_thread.json()[0]).decrypt_for(alice["user"]["id"], alice_priv) == secret_msg

    # Malformed base64 / invalid envelope lengths rejected cleanly
    bad_msg = await api_client.post(
        "/api/v1/messages",
        headers=alice_headers,
        json={
            "recipient_id": bob["user"]["id"],
            "ephemeral_public_key_b64": "!" * 44,
            "ciphertext_b64": "A" * 24,
            "msg_nonce_b64": "A" * 16,
            "wrapped_key_recipient_b64": "A" * 64,
            "recipient_wrap_nonce_b64": "A" * 16,
            "wrapped_key_sender_b64": "A" * 64,
            "sender_wrap_nonce_b64": "A" * 16,
            "created_at": created_at,
        },
    )
    assert bad_msg.status_code == 422
