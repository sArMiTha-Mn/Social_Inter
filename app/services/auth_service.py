"""Authentication, registration, and key-wrapping service."""

from __future__ import annotations

from typing import Any, Dict

from app.core.crypto_e2e import (
    generate_user_key_bundle,
    rewrap_private_key_with_new_password,
    unlock_private_key_b64,
)
from app.core.decorators import rate_limit, require_auth
from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    hash_password,
    needs_rehash,
    validate_password_strength,
    verify_password,
)
from app.db.repositories import UserRepository
from app.models.user import User


class AuthService:
    """Handles user registration, authentication, and password/key rotation."""

    def __init__(self, user_repo: UserRepository) -> None:
        self.user_repo = user_repo

    @rate_limit(max_calls=15, period_seconds=60, scope="register")
    async def register(
        self,
        *,
        username: str,
        email: str,
        password: str,
        display_name: str,
        department: str = "",
        bio: str = "",
    ) -> Dict[str, Any]:
        """Register a new user, hash password with Argon2id, and create an X25519 key bundle."""
        fields = User.validate_registration_fields(
            username=username,
            email=email,
            display_name=display_name,
            department=department,
            bio=bio,
        )
        validate_password_strength(password)

        if await self.user_repo.get_by_username(fields["username"]):
            raise ConflictError(f"Username '{fields['username']}' is already taken.")
        if await self.user_repo.get_by_email(fields["email"]):
            raise ConflictError(f"Email '{fields['email']}' is already registered.")

        pw_hash = hash_password(password)
        key_bundle = generate_user_key_bundle(password)

        row = await self.user_repo.create(
            username=fields["username"],
            email=fields["email"],
            password_hash=pw_hash,
            display_name=fields["display_name"],
            department=fields["department"],
            bio=fields["bio"],
            avatar_color=fields["avatar_color"],
            public_key_b64=key_bundle.public_key_b64,
            encrypted_private_key_b64=key_bundle.encrypted_private_key_b64,
            key_nonce_b64=key_bundle.key_nonce_b64,
            key_salt_b64=key_bundle.key_salt_b64,
        )
        user = User.from_row(row)
        token = create_access_token(user.id, user.username)
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": user.to_public_dict(),
            "key_bundle": {
                "public_key_b64": row["public_key_b64"],
                "encrypted_private_key_b64": row["encrypted_private_key_b64"],
                "key_nonce_b64": row["key_nonce_b64"],
                "key_salt_b64": row["key_salt_b64"],
            },
        }

    @rate_limit(max_calls=20, period_seconds=60, scope="login")
    async def login(self, *, username: str, password: str) -> Dict[str, Any]:
        """Authenticate an existing user and return JWT + encrypted X25519 key bundle."""
        cleaned_identity = username.strip().lower()
        row = await self.user_repo.get_by_username(cleaned_identity)
        if row is None and "@" in cleaned_identity:
            row = await self.user_repo.get_by_email(cleaned_identity)

        if row is None or not verify_password(password, row["password_hash"]):
            raise AuthenticationError("Invalid username/email or password.")

        if needs_rehash(row["password_hash"]):
            new_hash = hash_password(password)
            await self.user_repo.update_password_and_key(
                int(row["id"]),
                password_hash=new_hash,
                encrypted_private_key_b64=row["encrypted_private_key_b64"],
                key_nonce_b64=row["key_nonce_b64"],
                key_salt_b64=row["key_salt_b64"],
            )

        await self.user_repo.touch_last_seen(int(row["id"]))
        user = User.from_row(row)
        token = create_access_token(user.id, user.username)
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": user.to_public_dict(),
            "key_bundle": {
                "public_key_b64": row["public_key_b64"],
                "encrypted_private_key_b64": row["encrypted_private_key_b64"],
                "key_nonce_b64": row["key_nonce_b64"],
                "key_salt_b64": row["key_salt_b64"],
            },
        }

    @require_auth
    async def change_password(
        self,
        *,
        current_user: User,
        current_password: str,
        new_password: str,
    ) -> None:
        """Verify current password, update Argon2id hash, and re-wrap X25519 private key."""
        row = await self.user_repo.get_by_id(current_user.id)
        if row is None or not verify_password(current_password, row["password_hash"]):
            raise AuthenticationError("Current password is incorrect.")

        validate_password_strength(new_password)
        raw_priv_b64 = unlock_private_key_b64(
            password=current_password,
            encrypted_private_key_b64=row["encrypted_private_key_b64"],
            key_nonce_b64=row["key_nonce_b64"],
            key_salt_b64=row["key_salt_b64"],
        )
        new_hash = hash_password(new_password)
        wrapped_priv, new_nonce, new_salt = rewrap_private_key_with_new_password(
            raw_priv_b64,
            new_password,
        )
        await self.user_repo.update_password_and_key(
            current_user.id,
            password_hash=new_hash,
            encrypted_private_key_b64=wrapped_priv,
            key_nonce_b64=new_nonce,
            key_salt_b64=new_salt,
        )
