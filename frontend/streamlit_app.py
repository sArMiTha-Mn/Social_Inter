"""Main Streamlit entrypoint for IntraSocial LAN-based Internal Social Platform."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Ensure project root is importable when executed via `streamlit run frontend/streamlit_app.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.decorators import ui_login_required
from app.core.security import escape_html_text
from frontend.api_client import ApiError, IntraSocialClient, run_async
from frontend.components.styles import inject_global_styles
from frontend.views.auth_view import render_auth_view
from frontend.views.directory_view import render_directory_view
from frontend.views.feed_view import render_feed_view
from frontend.views.messages_view import render_messages_view
from frontend.views.profile_view import render_profile_view


st.set_page_config(
    page_title="IntraSocial · LAN Social Platform",
    page_icon="💬",
    layout="centered",
    initial_sidebar_state="auto",
)


def _logout() -> None:
    for key in (
        "access_token",
        "current_user",
        "private_key_b64",
        "feed_posts",
        "feed_next_cursor",
        "feed_has_more",
        "feed_initialized",
        "selected_chat_peer_id",
        "feed_author_filter_id",
        "feed_author_filter_name",
    ):
        st.session_state.pop(key, None)
    st.session_state["active_page"] = "Feed"


def _render_unauthenticated() -> None:
    client = IntraSocialClient()
    render_auth_view(client)


@ui_login_required(_render_unauthenticated)
def _render_authenticated_app() -> None:
    client = IntraSocialClient()
    token: str = st.session_state["access_token"]

    try:
        # Concurrent async fetch of profile, unread message count, and directory snapshot
        current_user, unread_count, _ = run_async(client.fetch_dashboard_snapshot(token))
        st.session_state["current_user"] = current_user
    except ApiError as exc:
        if exc.status_code == 401:
            _logout()
            st.warning("Your session expired. Please sign in again.")
            st.rerun()
            return
        st.error(exc.message)
        return

    pages = ["Feed", "Messages", "People", "Profile"]
    if st.session_state.get("active_page") not in pages:
        st.session_state["active_page"] = "Feed"

    # Sidebar Navigation
    with st.sidebar:
        st.markdown(f"### {escape_html_text(current_user['display_name'])}")
        st.caption(f"@{current_user['username']} · {current_user.get('department') or 'Internal LAN'}")
        st.divider()

        for page_name in pages:
            label = (
                f"Messages ({unread_count})"
                if page_name == "Messages" and unread_count > 0
                else page_name
            )
            btn_type = "primary" if st.session_state["active_page"] == page_name else "secondary"
            if st.button(label, key=f"nav_side_{page_name}", type=btn_type, use_container_width=True):
                st.session_state["active_page"] = page_name
                st.rerun()

        st.divider()
        if st.button("Sign Out", use_container_width=True):
            _logout()
            st.rerun()

    # Compact Header + Mobile-friendly Top Navigation Row
    st.markdown(
        f"""
        <div class="intra-header">
            <div>
                <div class="intra-brand">IntraSocial</div>
                <div class="intra-subtitle">Signed in as {escape_html_text(current_user['display_name'])} (@{escape_html_text(current_user['username'])})</div>
            </div>
            <span class="e2ee-pill">LAN Connected</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    nav_cols = st.columns(4)
    for idx, page_name in enumerate(pages):
        label = (
            f"Messages ({unread_count})"
            if page_name == "Messages" and unread_count > 0
            else page_name
        )
        btn_type = "primary" if st.session_state["active_page"] == page_name else "secondary"
        if nav_cols[idx].button(label, key=f"nav_top_{page_name}", type=btn_type, use_container_width=True):
            st.session_state["active_page"] = page_name
            st.rerun()

    st.write("")

    active = st.session_state["active_page"]
    if active == "Feed":
        render_feed_view(client, token, current_user)
    elif active == "Messages":
        render_messages_view(client, token, current_user)
    elif active == "People":
        render_directory_view(client, token, current_user)
    elif active == "Profile":
        render_profile_view(client, token, current_user)


def main() -> None:
    inject_global_styles()
    _render_authenticated_app()


if __name__ == "__main__":
    main()
