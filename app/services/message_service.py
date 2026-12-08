"""Private messaging service handling zero-plaintext E2EE message envelopes."""

from __future__ import annotations

import base64
import binascii
from datetime import datetime
from typing import Any, Dict, List

from app.core.decorators import rate_limit, require_auth
from app.core.exceptions import NotFoundError, ValidationError
from app.db.repositories import MessageRepository, UserRepository
from app.models.message import Message
from app.models.user import User


def _validate_b64_bytes(value: str, expected_len: int | None, field_name: str) -> None:
    try:
        raw = base64.b64decode(value.encode("ascii"), validate=True)
    except (ValueError, binascii.Error, UnicodeEncodeError) as exc:
        raise ValidationError(f"Invalid base64 encoding in '{field_name}'.") from exc
    if expected_len is not None and len(raw) != expected_len:
        raise ValidationError(f"Invalid byte length for '{field_name}'.")


class MessageService:
    """Stores and retrieves E2EE private message envelopes without ever seeing plaintext."""

    def __init__(self, message_repo: MessageRepository, user_repo: UserRepository) -> None:
        self.message_repo = message_repo
        self.user_repo = user_repo

    @require_auth
    @rate_limit(max_calls=60, period_seconds=60, scope="send_message")
    async def send_encrypted_message(
        self,
        *,
        current_user: User,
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
        """Persist a client-encrypted private message envelope after verifying recipient."""
        if recipient_id == current_user.id:
            raise ValidationError("You cannot send a private message to yourself.")

        try:
            datetime.fromisoformat(created_at)
        except ValueError as exc:
            raise ValidationError("Invalid ISO-8601 timestamp in 'created_at'.") from exc

        _validate_b64_bytes(ephemeral_public_key_b64, 32, "ephemeral_public_key_b64")
        _validate_b64_bytes(msg_nonce_b64, 12, "msg_nonce_b64")
        _validate_b64_bytes(recipient_wrap_nonce_b64, 12, "recipient_wrap_nonce_b64")
        _validate_b64_bytes(sender_wrap_nonce_b64, 12, "sender_wrap_nonce_b64")
        _validate_b64_bytes(ciphertext_b64, None, "ciphertext_b64")
        _validate_b64_bytes(wrapped_key_recipient_b64, 48, "wrapped_key_recipient_b64")
        _validate_b64_bytes(wrapped_key_sender_b64, 48, "wrapped_key_sender_b64")

        recipient_row = await self.user_repo.get_by_id(recipient_id)
        if recipient_row is None:
            raise NotFoundError("Recipient user not found.")

        row = await self.message_repo.create_message(
            sender_id=current_user.id,
            recipient_id=recipient_id,
            ephemeral_public_key_b64=ephemeral_public_key_b64,
            ciphertext_b64=ciphertext_b64,
            msg_nonce_b64=msg_nonce_b64,
            wrapped_key_recipient_b64=wrapped_key_recipient_b64,
            recipient_wrap_nonce_b64=recipient_wrap_nonce_b64,
            wrapped_key_sender_b64=wrapped_key_sender_b64,
            sender_wrap_nonce_b64=sender_wrap_nonce_b64,
            created_at=created_at,
        )
        return Message.from_row(row).to_dict()

    @require_auth
    async def get_thread(
        self,
        *,
        current_user: User,
        peer_id: int,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Fetch encrypted thread between current user and peer, marking incoming as read."""
        peer_row = await self.user_repo.get_by_id(peer_id)
        if peer_row is None:
            raise NotFoundError("Conversation peer not found.")

        await self.message_repo.mark_thread_read(current_user.id, peer_id)
        rows = await self.message_repo.list_thread(
            current_user.id,
            peer_id,
            limit=min(max(limit, 1), 250),
        )
        return [Message.from_row(r).to_dict() for r in rows]

    @require_auth
    async def list_conversations(self, *, current_user: User) -> List[Dict[str, Any]]:
        """List conversation partners with unread counts and latest timestamps."""
        rows = await self.message_repo.list_conversations(current_user.id)
        for item in rows:
            item["unread_count"] = int(item.get("unread_count") or 0)
        return rows

    @require_auth
    async def get_unread_count(self, *, current_user: User) -> int:
        """Return total unread E2EE messages for the authenticated user."""
        return await self.message_repo.count_unread(current_user.id)
