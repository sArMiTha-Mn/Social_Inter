"""Authentication view: Sign In and Create Account."""

from __future__ import annotations

import streamlit as st

from app.core.crypto_e2e import unlock_private_key_b64
from frontend.api_client import ApiError, IntraSocialClient, run_async


def _store_auth_session(auth_payload: dict, password: str) -> None:
    """Persist JWT, user profile, and unlocked X25519 private key in Streamlit session_state."""
    key_bundle = auth_payload["key_bundle"]
    unlocked_priv_b64 = unlock_private_key_b64(
        password=password,
        encrypted_private_key_b64=key_bundle["encrypted_private_key_b64"],
        key_nonce_b64=key_bundle["key_nonce_b64"],
        key_salt_b64=key_bundle["key_salt_b64"],
    )
    st.session_state["access_token"] = auth_payload["access_token"]
    st.session_state["current_user"] = auth_payload["user"]
    st.session_state["private_key_b64"] = unlocked_priv_b64
    st.session_state["active_page"] = "Feed"


def render_auth_view(client: IntraSocialClient) -> None:
    """Render login and registration tabs."""
    st.markdown(
        """
        <div class="intra-header">
            <div>
                <div class="intra-brand">IntraSocial</div>
                <div class="intra-subtitle">Private LAN Social Network · End-to-End Encrypted Messaging</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    left, center, right = st.columns([1, 2.4, 1])
    with center:
        login_tab, register_tab = st.tabs(["Sign In", "Create Account"])

        with login_tab:
            with st.form("login_form"):
                st.subheader("Welcome back")
                username = st.text_input("Username or Email", placeholder="e.g. alex.chen")
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)
                if submitted:
                    if not username.strip() or not password:
                        st.error("Please enter both your username/email and password.")
                    else:
                        try:
                            payload = run_async(client.login(username=username, password=password))
                            _store_auth_session(payload, password)
                            st.toast("Signed in successfully.")
                            st.rerun()
                        except ApiError as exc:
                            st.error(exc.message)

        with register_tab:
            with st.form("register_form"):
                st.subheader("Join your LAN workspace")
                r_display = st.text_input("Full Name *", placeholder="e.g. Alex Chen", max_chars=60)
                r_username = st.text_input(
                    "Username *",
                    placeholder="3-30 chars (letters, numbers, ., _, -)",
                    max_chars=30,
                )
                r_email = st.text_input("Work / Internal Email *", placeholder="alex@company.local", max_chars=120)
                r_dept = st.text_input("Department / Team", placeholder="e.g. Engineering", max_chars=60)
                r_bio = st.text_area("Short Bio", placeholder="What are you working on?", max_chars=300, height=75)
                r_pass = st.text_input("Password * (min 8 chars, include letter & number)", type="password")
                r_pass2 = st.text_input("Confirm Password *", type="password")
                reg_submitted = st.form_submit_button(
                    "Create Account",
                    type="primary",
                    use_container_width=True,
                )
                if reg_submitted:
                    if r_pass != r_pass2:
                        st.error("Passwords do not match.")
                    else:
                        try:
                            payload = run_async(
                                client.register(
                                    username=r_username,
                                    email=r_email,
                                    password=r_pass,
                                    display_name=r_display,
                                    department=r_dept,
                                    bio=r_bio,
                                )
                            )
                            _store_auth_session(payload, r_pass)
                            st.toast("Account created! Encryption keys generated.")
                            st.rerun()
                        except ApiError as exc:
                            st.error(exc.message)
