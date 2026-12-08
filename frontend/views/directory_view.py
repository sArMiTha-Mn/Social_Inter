"""User directory view for searching and discovering registered LAN colleagues."""

from __future__ import annotations

from typing import Any, Dict

import streamlit as st

from app.core.security import escape_html_text
from frontend.api_client import ApiError, IntraSocialClient, run_async
from frontend.components.styles import render_avatar_html


def render_directory_view(client: IntraSocialClient, token: str, current_user: Dict[str, Any]) -> None:
    """Render searchable user directory with direct Message and View Posts actions."""
    st.subheader("People Directory")
    query = st.text_input(
        "Search colleagues",
        placeholder="Search by name, @username, or department...",
    )

    try:
        users = run_async(client.search_users(token, query=query, limit=100))
    except ApiError as exc:
        st.error(exc.message)
        return

    if not users:
        st.info("No registered users matched your search.")
        return

    st.caption(f"Showing {len(users)} registered user(s) on this LAN instance")

    cols = st.columns(2)
    for idx, user in enumerate(users):
        uid = int(user["id"])
        is_self = uid == int(current_user["id"])
        with cols[idx % 2]:
            with st.container(border=True):
                avatar = render_avatar_html(
                    user["display_name"],
                    user["username"],
                    user["avatar_color"],
                )
                d_name = escape_html_text(user["display_name"])
                u_name = escape_html_text(user["username"])
                dept = escape_html_text(user.get("department") or "General")
                status_text = escape_html_text(user.get("status_text") or "Available")
                bio = escape_html_text(user.get("bio") or "No bio provided yet.")

                st.markdown(
                    f"""
                    <div class="intra-card-header" style="margin-bottom:0.4rem;">
                        {avatar}
                        <div class="intra-meta">
                            <span class="intra-author">{d_name}</span>
                            <span class="intra-sub">@{u_name} · {dept}</span>
                        </div>
                        <span class="intra-badge">{status_text}</span>
                    </div>
                    <div style="font-size:0.88rem;opacity:0.9;margin-bottom:0.6rem;">{bio}</div>
                    """,
                    unsafe_allow_html=True,
                )

                b1, b2 = st.columns(2)
                if b1.button("View Posts", key=f"dir_posts_{uid}", use_container_width=True):
                    st.session_state["feed_author_filter_id"] = uid
                    st.session_state["feed_author_filter_name"] = user["display_name"]
                    st.session_state["feed_initialized"] = False
                    st.session_state["active_page"] = "Feed"
                    st.rerun()

                if not is_self:
                    if b2.button("Message", key=f"dir_msg_{uid}", type="primary", use_container_width=True):
                        st.session_state["selected_chat_peer_id"] = uid
                        st.session_state["active_page"] = "Messages"
                        st.rerun()
                else:
                    if b2.button("Edit Profile", key=f"dir_self_{uid}", use_container_width=True):
                        st.session_state["active_page"] = "Profile"
                        st.rerun()
