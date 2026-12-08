"""Pydantic v2 request and response schemas for the REST API."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


# --- Auth ---

class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=30)
    email: str = Field(..., max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    display_name: str = Field(..., min_length=1, max_length=60)
    department: str = Field(default="", max_length=60)
    bio: str = Field(default="", max_length=300)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=60)
    password: str = Field(..., min_length=1, max_length=128)


class UserPublicOut(BaseModel):
    id: int
    username: str
    email: str
    display_name: str
    department: str
    bio: str
    status_text: str
    avatar_color: str
    initials: str
    public_key_b64: str
    created_at: str
    updated_at: str
    last_seen_at: str


class EncryptedKeyBundleOut(BaseModel):
    public_key_b64: str
    encrypted_private_key_b64: str
    key_nonce_b64: str
    key_salt_b64: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublicOut
    key_bundle: EncryptedKeyBundleOut


# --- User Profile ---

class ProfileUpdateRequest(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=60)
    department: str = Field(default="", max_length=60)
    bio: str = Field(default="", max_length=300)
    status_text: str = Field(default="Available", max_length=40)
    avatar_color: str = Field(default="#2563EB", pattern=r"^#[0-9a-fA-F]{6}$")


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


# --- Posts & Comments ---

class PostCreateRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)
    category: str = Field(default="General", max_length=30)


class PostUpdateRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)
    category: str = Field(default="General", max_length=30)


class PostOut(BaseModel):
    id: int
    author_id: int
    content: str
    category: str
    created_at: str
    updated_at: str
    is_edited: bool
    author_username: str
    author_display_name: str
    author_department: str
    author_avatar_color: str
    like_count: int
    comment_count: int
    liked_by_me: bool


class FeedPageOut(BaseModel):
    items: List[PostOut]
    next_cursor: Optional[int]
    has_more: bool


class LikeToggleOut(BaseModel):
    post_id: int
    liked: bool
    like_count: int


class CommentCreateRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=1000)


class CommentOut(BaseModel):
    id: int
    post_id: int
    author_id: int
    content: str
    created_at: str
    author_username: str
    author_display_name: str
    author_avatar_color: str


# --- Private E2EE Messaging ---

class MessageSendRequest(BaseModel):
    recipient_id: int = Field(..., gt=0)
    ephemeral_public_key_b64: str = Field(..., min_length=40, max_length=64)
    ciphertext_b64: str = Field(..., min_length=16, max_length=16384)
    msg_nonce_b64: str = Field(..., min_length=16, max_length=32)
    wrapped_key_recipient_b64: str = Field(..., min_length=40, max_length=128)
    recipient_wrap_nonce_b64: str = Field(..., min_length=16, max_length=32)
    wrapped_key_sender_b64: str = Field(..., min_length=40, max_length=128)
    sender_wrap_nonce_b64: str = Field(..., min_length=16, max_length=32)
    created_at: str = Field(..., min_length=10, max_length=64)


class MessageOut(BaseModel):
    id: int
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
    created_at: str


class ConversationSummaryOut(BaseModel):
    peer_id: int
    peer_username: str
    peer_display_name: str
    peer_department: str
    peer_status_text: str
    peer_avatar_color: str
    peer_public_key_b64: str
    last_message_at: str
    unread_count: int


class UnreadCountOut(BaseModel):
    unread_count: int
