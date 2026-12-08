"""Private E2EE messaging inbox and conversation view."""

from __future__ import annotations

from typing import Any, Dict, List

import streamlit as st

from frontend.api_client import ApiError, IntraSocialClient, run_async
from frontend.components.chat_panel import render_chat_panel


def render_messages_view(client: IntraSocialClient, token: str, current_user: Dict[str, Any]) -> None:
    """Render conversation selector and active E2EE chat panel."""
    st.subheader("Private Messages")

    try:
        conversations = run_async(client.list_conversations(token))
        all_users = run_async(client.search_users(token, limit=100))
    except ApiError as exc:
        st.error(exc.message)
        return

    peers = [u for u in all_users if int(u["id"]) != int(current_user["id"])]
    if not peers:
        st.info("No other users have registered on this LAN instance yet. Invite a colleague to join!")
        return

    peers_by_id: Dict[int, Dict[str, Any]] = {int(u["id"]): u for u in peers}
    selected_peer_id = st.session_state.get("selected_chat_peer_id")
    if selected_peer_id not in peers_by_id:
        selected_peer_id = (
            int(conversations[0]["peer_id"])
            if conversations and int(conversations[0]["peer_id"]) in peers_by_id
            else peers[0]["id"]
        )
        st.session_state["selected_chat_peer_id"] = int(selected_peer_id)

    left_col, right_col = st.columns([1.3, 2.7])

    with left_col:
        with st.container(border=True):
            st.markdown("**Start or Switch Chat**")
            peer_options = list(peers_by_id.keys())
            chosen_id = st.selectbox(
                "Select colleague",
                options=peer_options,
                index=peer_options.index(int(st.session_state["selected_chat_peer_id"])),
                format_func=lambda pid: f"{peers_by_id[pid]['display_name']} (@{peers_by_id[pid]['username']})",
                label_visibility="collapsed",
            )
            if int(chosen_id) != int(st.session_state["selected_chat_peer_id"]):
                st.session_state["selected_chat_peer_id"] = int(chosen_id)
                st.rerun()

            st.divider()
            st.markdown("**Recent Threads**")
            if not conversations:
                st.caption("No conversations started yet.")
            else:
                for conv in conversations:
                    pid = int(conv["peer_id"])
                    unread = int(conv.get("unread_count", 0))
                    badge = f" ({unread} new)" if unread > 0 else ""
                    label = f"{conv['peer_display_name']}{badge}"
                    btn_type = "primary" if pid == int(st.session_state["selected_chat_peer_id"]) else "secondary"
                    if st.button(label, key=f"conv_btn_{pid}", type=btn_type, use_container_width=True):
                        st.session_state["selected_chat_peer_id"] = pid
                        st.rerun()

    with right_col:
        active_peer = peers_by_id[int(st.session_state["selected_chat_peer_id"])]
        render_chat_panel(
            client=client,
            token=token,
            current_user=current_user,
            peer=active_peer,
            private_key_b64=st.session_state.get("private_key_b64"),
        )
