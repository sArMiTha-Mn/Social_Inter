"""Unit tests for X25519 + Argon2id + HKDF-SHA256 + AES-256-GCM end-to-end encryption."""

from __future__ import annotations

import base64

import pytest

from app.core.crypto_e2e import (
    decrypt_message,
    encrypt_message,
    generate_user_key_bundle,
    rewrap_private_key_with_new_password,
    unlock_private_key_b64,
)
from app.core.exceptions import AuthenticationError


def test_key_bundle_unlock_and_wrong_password_rejected() -> None:
    bundle = generate_user_key_bundle("CorrectPass123")
    priv_b64 = unlock_private_key_b64(
        "CorrectPass123",
        bundle.encrypted_private_key_b64,
        bundle.key_nonce_b64,
        bundle.key_salt_b64,
    )
    assert len(base64.b64decode(priv_b64)) == 32

    with pytest.raises(AuthenticationError):
        unlock_private_key_b64(
            "WrongPass999",
            bundle.encrypted_private_key_b64,
            bundle.key_nonce_b64,
            bundle.key_salt_b64,
        )


def test_e2ee_roundtrip_sender_recipient_and_third_party_blocked() -> None:
    alice = generate_user_key_bundle("AlicePass1!")
    bob = generate_user_key_bundle("BobPass2@")
    eve = generate_user_key_bundle("EvePass3#")

    alice_priv = unlock_private_key_b64(
        "AlicePass1!",
        alice.encrypted_private_key_b64,
        alice.key_nonce_b64,
        alice.key_salt_b64,
    )
    bob_priv = unlock_private_key_b64(
        "BobPass2@",
        bob.encrypted_private_key_b64,
        bob.key_nonce_b64,
        bob.key_salt_b64,
    )
    eve_priv = unlock_private_key_b64(
        "EvePass3#",
        eve.encrypted_private_key_b64,
        eve.key_nonce_b64,
        eve.key_salt_b64,
    )

    secret_text = "Quarterly budget review is at 3 PM in Room 4B."
    created_at = "2026-12-07T10:00:00+00:00"
    payload = encrypt_message(
        plaintext=secret_text,
        sender_id=1,
        recipient_id=2,
        created_at=created_at,
        sender_public_key_b64=alice.public_key_b64,
        recipient_public_key_b64=bob.public_key_b64,
    )

    assert secret_text.encode() not in base64.b64decode(payload.ciphertext_b64)
    assert decrypt_message(payload, 1, 2, created_at, viewer_user_id=2, viewer_private_key_b64=bob_priv) == secret_text
    assert decrypt_message(payload, 1, 2, created_at, viewer_user_id=1, viewer_private_key_b64=alice_priv) == secret_text

    with pytest.raises(AuthenticationError):
        decrypt_message(payload, 1, 2, created_at, viewer_user_id=3, viewer_private_key_b64=eve_priv)


def test_tampered_ciphertext_or_metadata_fails_gcm_verification() -> None:
    alice = generate_user_key_bundle("AlicePass1!")
    bob = generate_user_key_bundle("BobPass2@")
    bob_priv = unlock_private_key_b64(
        "BobPass2@",
        bob.encrypted_private_key_b64,
        bob.key_nonce_b64,
        bob.key_salt_b64,
    )

    created_at = "2026-12-07T10:00:00+00:00"
    payload = encrypt_message(
        plaintext="Meet at server rack 2",
        sender_id=1,
        recipient_id=2,
        created_at=created_at,
        sender_public_key_b64=alice.public_key_b64,
        recipient_public_key_b64=bob.public_key_b64,
    )

    # Tamper with timestamp AAD
    with pytest.raises(ValueError):
        decrypt_message(
            payload,
            sender_id=1,
            recipient_id=2,
            created_at="2026-12-07T10:00:01+00:00",
            viewer_user_id=2,
            viewer_private_key_b64=bob_priv,
        )


def test_rewrap_private_key_preserves_key_material_across_password_change() -> None:
    bundle = generate_user_key_bundle("OldPass123")
    raw_priv = unlock_private_key_b64(
        "OldPass123",
        bundle.encrypted_private_key_b64,
        bundle.key_nonce_b64,
        bundle.key_salt_b64,
    )
    new_wrapped, new_nonce, new_salt = rewrap_private_key_with_new_password(raw_priv, "NewPass456")
    unlocked_after = unlock_private_key_b64("NewPass456", new_wrapped, new_nonce, new_salt)
    assert unlocked_after == raw_priv
