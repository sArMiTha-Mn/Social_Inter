"""User profile editor and password/encryption key rotation view."""

from __future__ import annotations

import hashlib
from typing import Any, Dict

import streamlit as st

from app.core.security import escape_html_text
from frontend.api_client import ApiError, IntraSocialClient, run_async
from frontend.components.styles import render_avatar_html


_STATUS_OPTIONS = ["Available", "In a Meeting", "Deep Work", "Away", "On LAN"]


def render_profile_view(client: IntraSocialClient, token: str, current_user: Dict[str, Any]) -> None:
    """Render editable user profile and password/E2EE key management."""
    st.subheader("My Profile & Security")

    avatar = render_avatar_html(
        current_user["display_name"],
        current_user["username"],
        current_user["avatar_color"],
    )
    st.markdown(
        f"""
        <div class="intra-card">
            <div class="intra-card-header" style="margin-bottom:0;">
                {avatar}
                <div class="intra-meta">
                    <span class="intra-author">{escape_html_text(current_user['display_name'])}</span>
                    <span class="intra-sub">@{escape_html_text(current_user['username'])} · {escape_html_text(current_user['email'])}</span>
                </div>
                <span class="intra-badge">{escape_html_text(current_user.get('status_text', 'Available'))}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_profile, tab_security = st.tabs(["Edit Profile", "Password & Encryption Key"])

    with tab_profile:
        with st.form("edit_profile_form"):
            display_name = st.text_input("Display Name", value=current_user["display_name"], max_chars=60)
            department = st.text_input("Department / Team", value=current_user.get("department", ""), max_chars=60)
            current_status = current_user.get("status_text", "Available")
            status_idx = _STATUS_OPTIONS.index(current_status) if current_status in _STATUS_OPTIONS else 0
            status_choice = st.selectbox("Status", _STATUS_OPTIONS, index=status_idx)
            avatar_color = st.color_picker("Avatar Accent Color", value=current_user.get("avatar_color", "#2563EB"))
            bio = st.text_area("Bio", value=current_user.get("bio", ""), max_chars=300, height=90)

            if st.form_submit_button("Save Profile", type="primary"):
                try:
                    updated = run_async(
                        client.update_my_profile(
                            token,
                            display_name=display_name,
                            department=department,
                            bio=bio,
                            status_text=status_choice,
                            avatar_color=avatar_color,
                        )
                    )
                    st.session_state["current_user"] = updated
                    st.toast("Profile updated.")
                    st.rerun()
                except ApiError as exc:
                    st.error(exc.message)

    with tab_security:
        pub_b64 = current_user.get("public_key_b64", "")
        fingerprint = hashlib.sha256(pub_b64.encode("ascii")).hexdigest()[:24].upper()
        grouped_fp = ":".join(fingerprint[i : i + 4] for i in range(0, len(fingerprint), 4))
        st.info(
            f"**X25519 Public Key Fingerprint:** `{grouped_fp}`  \n"
            "Your private messaging key is encrypted at rest using your password (Argon2id + AES-256-GCM)."
        )

        with st.form("change_password_form", clear_on_submit=True):
            st.markdown("**Change Password** (automatically re-wraps your E2EE private key)")
            cur_pw = st.text_input("Current Password", type="password")
            new_pw = st.text_input("New Password (min 8 chars, letter + number)", type="password")
            new_pw2 = st.text_input("Confirm New Password", type="password")
            if st.form_submit_button("Update Password", type="primary"):
                if new_pw != new_pw2:
                    st.error("New passwords do not match.")
                else:
                    try:
                        run_async(
                            client.change_password(
                                token,
                                current_password=cur_pw,
                                new_password=new_pw,
                            )
                        )
                        st.success("Password and E2EE key wrapper updated successfully.")
                    except ApiError as exc:
                        st.error(exc.message)
