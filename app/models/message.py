"""Message OOP domain class encapsulating E2EE private messaging."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from app.core.crypto_e2e import (
    EncryptedMessagePayload,
    decrypt_message,
    encrypt_message,
)
from app.core.security import sanitize_plain_text
from app.models.base import BaseEntity


@dataclass
class Message(BaseEntity):
    """Represents an end-to-end encrypted private message between two users."""

    sender_id: int
    recipient_id: int
    ephemeral_public_key_b64: str
    ciphertext_b64: str
    msg_nonce_b64: str
    wrapped_key_recipient_b64: str
    recipient_wrap_nonce_b64: str
    wrapped_key_sender_b64: str
    sender_wrap_nonce_b64: str
    is_read: bool

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "Message":
        """Instantiate a Message object from a database row."""
        return cls(
            id=int(row["id"]),
            sender_id=int(row["sender_id"]),
            recipient_id=int(row["recipient_id"]),
            ephemeral_public_key_b64=row["ephemeral_public_key_b64"],
            ciphertext_b64=row["ciphertext_b64"],
            msg_nonce_b64=row["msg_nonce_b64"],
            wrapped_key_recipient_b64=row["wrapped_key_recipient_b64"],
            recipient_wrap_nonce_b64=row["recipient_wrap_nonce_b64"],
            wrapped_key_sender_b64=row["wrapped_key_sender_b64"],
            sender_wrap_nonce_b64=row["sender_wrap_nonce_b64"],
            is_read=bool(row.get("is_read", 0)),
            created_at=row["created_at"],
        )

    @staticmethod
    def build_encrypted(
        *,
        plaintext: str,
        sender_id: int,
        recipient_id: int,
        created_at: str,
        sender_public_key_b64: str,
        recipient_public_key_b64: str,
    ) -> EncryptedMessagePayload:
        """Validate plaintext and produce an E2EE payload for sender & recipient."""
        clean_text = sanitize_plain_text(plaintext, max_length=4000)
        return encrypt_message(
            plaintext=clean_text,
            sender_id=sender_id,
            recipient_id=recipient_id,
            created_at=created_at,
            sender_public_key_b64=sender_public_key_b64,
            recipient_public_key_b64=recipient_public_key_b64,
        )

    def to_encrypted_payload(self) -> EncryptedMessagePayload:
        """Return cryptographic fields packaged as an EncryptedMessagePayload."""
        return EncryptedMessagePayload(
            ephemeral_public_key_b64=self.ephemeral_public_key_b64,
            ciphertext_b64=self.ciphertext_b64,
            msg_nonce_b64=self.msg_nonce_b64,
            wrapped_key_recipient_b64=self.wrapped_key_recipient_b64,
            recipient_wrap_nonce_b64=self.recipient_wrap_nonce_b64,
            wrapped_key_sender_b64=self.wrapped_key_sender_b64,
            sender_wrap_nonce_b64=self.sender_wrap_nonce_b64,
        )

    def decrypt_for(self, viewer_user_id: int, viewer_private_key_b64: Optional[str]) -> Optional[str]:
        """Attempt to decrypt message content using the viewer's unlocked X25519 private key."""
        if not viewer_private_key_b64:
            return None
        return decrypt_message(
            payload=self.to_encrypted_payload(),
            sender_id=self.sender_id,
            recipient_id=self.recipient_id,
            created_at=self.created_at,
            viewer_user_id=viewer_user_id,
            viewer_private_key_b64=viewer_private_key_b64,
        )
