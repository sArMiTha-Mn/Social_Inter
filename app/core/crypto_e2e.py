"""End-to-End Encryption (E2EE) primitives using PyCA cryptography.

Implements genuine E2EE without custom cryptographic algorithms:
- Identity keys: X25519 (Curve25519 ECDH)
- Password-based key wrapping: Argon2id KEK + AES-256-GCM
- Per-message encryption: Random 256-bit DEK + AES-256-GCM with authenticated AAD
- Dual key wrapping: Ephemeral X25519 + HKDF-SHA256 wraps DEK for both recipient and sender
"""

from __future__ import annotations

import base64
import os
from dataclasses import dataclass
from typing import Tuple

from argon2.low_level import Type, hash_secret_raw
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.exceptions import AuthenticationError, ValidationError


_PRIVKEY_WRAP_AAD = b"intrasocial-x25519-privkey-v1"
_RECIPIENT_HKDF_INFO = b"intrasocial-msg-dek-recipient-v1"
_SENDER_HKDF_INFO = b"intrasocial-msg-dek-sender-v1"


def _b64e(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _b64d(encoded: str) -> bytes:
    return base64.b64decode(encoded.encode("ascii"))


def _derive_kek_from_password(password: str, salt: bytes) -> bytes:
    """Derive a 256-bit Key Encryption Key (KEK) from user password via Argon2id."""
    return hash_secret_raw(
        secret=password.encode("utf-8"),
        salt=salt,
        time_cost=2,
        memory_cost=65536,
        parallelism=2,
        hash_len=32,
        type=Type.ID,
    )


@dataclass(frozen=True)
class EncryptedKeyBundle:
    """Serialized X25519 public key and password-wrapped private key."""

    public_key_b64: str
    encrypted_private_key_b64: str
    key_nonce_b64: str
    key_salt_b64: str


@dataclass(frozen=True)
class EncryptedMessagePayload:
    """Encrypted private message bundle stored by server/DB without plaintext."""

    ephemeral_public_key_b64: str
    ciphertext_b64: str
    msg_nonce_b64: str
    wrapped_key_recipient_b64: str
    recipient_wrap_nonce_b64: str
    wrapped_key_sender_b64: str
    sender_wrap_nonce_b64: str


def generate_user_key_bundle(password: str) -> EncryptedKeyBundle:
    """Generate an X25519 keypair and encrypt the private key using the user's password."""
    private_key = x25519.X25519PrivateKey.generate()
    public_key = private_key.public_key()

    private_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )

    salt = os.urandom(16)
    nonce = os.urandom(12)
    kek = _derive_kek_from_password(password, salt)
    wrapped_priv = AESGCM(kek).encrypt(nonce, private_bytes, _PRIVKEY_WRAP_AAD)

    return EncryptedKeyBundle(
        public_key_b64=_b64e(public_bytes),
        encrypted_private_key_b64=_b64e(wrapped_priv),
        key_nonce_b64=_b64e(nonce),
        key_salt_b64=_b64e(salt),
    )


def unlock_private_key_b64(
    password: str,
    encrypted_private_key_b64: str,
    key_nonce_b64: str,
    key_salt_b64: str,
) -> str:
    """Decrypt a user's wrapped X25519 private key and return raw key bytes as base64."""
    salt = _b64d(key_salt_b64)
    nonce = _b64d(key_nonce_b64)
    wrapped = _b64d(encrypted_private_key_b64)
    kek = _derive_kek_from_password(password, salt)

    try:
        raw_priv = AESGCM(kek).decrypt(nonce, wrapped, _PRIVKEY_WRAP_AAD)
    except InvalidTag as exc:
        raise AuthenticationError("Failed to unlock encryption key with provided password.") from exc

    # Validate that decrypted bytes form a valid X25519 private key.
    x25519.X25519PrivateKey.from_private_bytes(raw_priv)
    return _b64e(raw_priv)


def rewrap_private_key_with_new_password(
    raw_private_key_b64: str,
    new_password: str,
) -> Tuple[str, str, str]:
    """Re-encrypt an already-unlocked X25519 private key under a new password KEK."""
    raw_priv = _b64d(raw_private_key_b64)
    x25519.X25519PrivateKey.from_private_bytes(raw_priv)

    new_salt = os.urandom(16)
    new_nonce = os.urandom(12)
    new_kek = _derive_kek_from_password(new_password, new_salt)
    wrapped = AESGCM(new_kek).encrypt(new_nonce, raw_priv, _PRIVKEY_WRAP_AAD)
    return _b64e(wrapped), _b64e(new_nonce), _b64e(new_salt)


def _derive_wrap_key(shared_secret: bytes, info: bytes) -> bytes:
    """Derive a 256-bit wrapping key from an X25519 shared secret using HKDF-SHA256."""
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=info,
    ).derive(shared_secret)


def _build_message_aad(sender_id: int, recipient_id: int, created_at: str) -> bytes:
    """Bind sender, recipient, and timestamp into authenticated encryption AAD."""
    return f"intrasocial:msg:v1:{sender_id}:{recipient_id}:{created_at}".encode("utf-8")


def encrypt_message(
    plaintext: str,
    sender_id: int,
    recipient_id: int,
    created_at: str,
    sender_public_key_b64: str,
    recipient_public_key_b64: str,
) -> EncryptedMessagePayload:
    """Encrypt a private message end-to-end using ephemeral X25519 + HKDF-SHA256 + AES-256-GCM."""
    if not plaintext:
        raise ValidationError("Message content cannot be empty.")

    sender_pub = x25519.X25519PublicKey.from_public_bytes(_b64d(sender_public_key_b64))
    recipient_pub = x25519.X25519PublicKey.from_public_bytes(_b64d(recipient_public_key_b64))

    ephemeral_priv = x25519.X25519PrivateKey.generate()
    ephemeral_pub_bytes = ephemeral_priv.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )

    aad = _build_message_aad(sender_id, recipient_id, created_at)
    dek = os.urandom(32)
    msg_nonce = os.urandom(12)
    ciphertext = AESGCM(dek).encrypt(msg_nonce, plaintext.encode("utf-8"), aad)

    # Wrap DEK for recipient
    shared_recipient = ephemeral_priv.exchange(recipient_pub)
    wrap_key_recipient = _derive_wrap_key(shared_recipient, _RECIPIENT_HKDF_INFO)
    recipient_wrap_nonce = os.urandom(12)
    wrapped_dek_recipient = AESGCM(wrap_key_recipient).encrypt(recipient_wrap_nonce, dek, aad)

    # Wrap DEK for sender so sender can read their own sent history
    shared_sender = ephemeral_priv.exchange(sender_pub)
    wrap_key_sender = _derive_wrap_key(shared_sender, _SENDER_HKDF_INFO)
    sender_wrap_nonce = os.urandom(12)
    wrapped_dek_sender = AESGCM(wrap_key_sender).encrypt(sender_wrap_nonce, dek, aad)

    return EncryptedMessagePayload(
        ephemeral_public_key_b64=_b64e(ephemeral_pub_bytes),
        ciphertext_b64=_b64e(ciphertext),
        msg_nonce_b64=_b64e(msg_nonce),
        wrapped_key_recipient_b64=_b64e(wrapped_dek_recipient),
        recipient_wrap_nonce_b64=_b64e(recipient_wrap_nonce),
        wrapped_key_sender_b64=_b64e(wrapped_dek_sender),
        sender_wrap_nonce_b64=_b64e(sender_wrap_nonce),
    )


def decrypt_message(
    payload: EncryptedMessagePayload,
    sender_id: int,
    recipient_id: int,
    created_at: str,
    viewer_user_id: int,
    viewer_private_key_b64: str,
) -> str:
    """Decrypt an E2EE message for either the sender or recipient using their X25519 private key."""
    if viewer_user_id not in (sender_id, recipient_id):
        raise AuthenticationError("User is not a participant in this encrypted message.")

    priv_key = x25519.X25519PrivateKey.from_private_bytes(_b64d(viewer_private_key_b64))
    eph_pub = x25519.X25519PublicKey.from_public_bytes(_b64d(payload.ephemeral_public_key_b64))
    aad = _build_message_aad(sender_id, recipient_id, created_at)

    shared = priv_key.exchange(eph_pub)

    # Try recipient wrap first if viewer is recipient; fall back to sender wrap if sender==recipient
    if viewer_user_id == recipient_id:
        wrap_key = _derive_wrap_key(shared, _RECIPIENT_HKDF_INFO)
        wrapped_dek = _b64d(payload.wrapped_key_recipient_b64)
        wrap_nonce = _b64d(payload.recipient_wrap_nonce_b64)
    else:
        wrap_key = _derive_wrap_key(shared, _SENDER_HKDF_INFO)
        wrapped_dek = _b64d(payload.wrapped_key_sender_b64)
        wrap_nonce = _b64d(payload.sender_wrap_nonce_b64)

    try:
        dek = AESGCM(wrap_key).decrypt(wrap_nonce, wrapped_dek, aad)
        plaintext_bytes = AESGCM(dek).decrypt(
            _b64d(payload.msg_nonce_b64),
            _b64d(payload.ciphertext_b64),
            aad,
        )
        return plaintext_bytes.decode("utf-8")
    except InvalidTag as exc:
        raise ValueError("Unable to decrypt message: authentication tag mismatch.") from exc
