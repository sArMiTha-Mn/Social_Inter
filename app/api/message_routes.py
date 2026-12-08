"""E2EE private messaging REST API endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_user, get_message_service
from app.models.schemas import (
    ConversationSummaryOut,
    MessageOut,
    MessageSendRequest,
    UnreadCountOut,
)
from app.models.user import User
from app.services.message_service import MessageService


router = APIRouter(prefix="/api/v1/messages", tags=["Private Messaging (E2EE)"])


@router.get("/unread-count", response_model=UnreadCountOut)
async def get_unread_count(
    current_user: User = Depends(get_current_user),
    message_service: MessageService = Depends(get_message_service),
) -> UnreadCountOut:
    """Return total unread private messages for the current user."""
    count = await message_service.get_unread_count(current_user=current_user)
    return UnreadCountOut(unread_count=count)


@router.get("/conversations", response_model=List[ConversationSummaryOut])
async def list_conversations(
    current_user: User = Depends(get_current_user),
    message_service: MessageService = Depends(get_message_service),
) -> List[ConversationSummaryOut]:
    """List peers the current user has exchanged private messages with."""
    items = await message_service.list_conversations(current_user=current_user)
    return [ConversationSummaryOut(**item) for item in items]


@router.get("/thread/{peer_id}", response_model=List[MessageOut])
async def get_thread(
    peer_id: int,
    limit: int = Query(default=100, ge=1, le=250),
    current_user: User = Depends(get_current_user),
    message_service: MessageService = Depends(get_message_service),
) -> List[MessageOut]:
    """Fetch encrypted messages between current user and peer."""
    items = await message_service.get_thread(
        current_user=current_user,
        peer_id=peer_id,
        limit=limit,
    )
    return [MessageOut(**item) for item in items]


@router.post("", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
async def send_message(
    payload: MessageSendRequest,
    current_user: User = Depends(get_current_user),
    message_service: MessageService = Depends(get_message_service),
) -> MessageOut:
    """Store an E2EE encrypted private message envelope."""
    item = await message_service.send_encrypted_message(
        current_user=current_user,
        recipient_id=payload.recipient_id,
        ephemeral_public_key_b64=payload.ephemeral_public_key_b64,
        ciphertext_b64=payload.ciphertext_b64,
        msg_nonce_b64=payload.msg_nonce_b64,
        wrapped_key_recipient_b64=payload.wrapped_key_recipient_b64,
        recipient_wrap_nonce_b64=payload.recipient_wrap_nonce_b64,
        wrapped_key_sender_b64=payload.wrapped_key_sender_b64,
        sender_wrap_nonce_b64=payload.sender_wrap_nonce_b64,
        created_at=payload.created_at,
    )
    return MessageOut(**item)
