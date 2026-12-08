"""E2EE chat panel component with near-real-time fragment polling."""

from __future__ import annotations

from typing import Any, Dict, Optional

import streamlit as st

from app.core.security import escape_html_text
from app.models.message import Message
from frontend.api_client import ApiError, IntraSocialClient, run_async
from frontend.components.styles import format_timestamp


def render_chat_panel(
    *,
    client: IntraSocialClient,
    token: str,
    current_user: Dict[str, Any],
    peer: Dict[str, Any],
    private_key_b64: Optional[str],
) -> None:
    """Render the active 1-to-1 E2EE chat thread and message composer."""
    peer_id = int(peer["id"])
    peer_name = peer.get("display_name") or peer.get("peer_display_name", "Colleague")
    peer_username = peer.get("username") or peer.get("peer_username", "")
    peer_pub_key = peer.get("public_key_b64") or peer.get("peer_public_key_b64", "")
    viewer_id = int(current_user["id"])

    st.markdown(
        f"""
        <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:0.5rem;margin-bottom:0.5rem;">
            <div>
                <h4 style="margin:0;">{escape_html_text(peer_name)} <span style="font-weight:400;color:#64748B;">@{escape_html_text(peer_username)}</span></h4>
            </div>
            <span class="e2ee-pill">🔒 E2EE Active (X25519 + AES-256-GCM)</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    @st.fragment(run_every="5s")
    def live_thread_fragment() -> None:
        try:
            raw_messages = run_async(client.get_thread(token, peer_id=peer_id, limit=100))
        except ApiError as exc:
            st.error(exc.message)
            return

        with st.container(height=380, border=True):
            if not raw_messages:
                st.caption("No messages yet. Say hello — messages are end-to-end encrypted.")
            else:
                for row in raw_messages:
                    msg = Message.from_row(row)
                    is_mine = msg.sender_id == viewer_id
                    try:
                        plaintext = msg.decrypt_for(viewer_id, private_key_b64)
                    except ValueError:
                        plaintext = "[Decryption error: integrity check failed]"

                    display_text = (
                        escape_html_text(plaintext)
                        if plaintext is not None
                        else "[Locked: sign in with password to decrypt]"
                    )
                    ts = escape_html_text(format_timestamp(msg.created_at))
                    cls = "mine" if is_mine else "theirs"
                    st.markdown(
                        f"""
                        <div class="chat-row {cls}">
                            <div class="chat-bubble {cls}">
                                {display_text}
                                <div class="chat-time">{ts}</div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

    live_thread_fragment()

    with st.form(key=f"chat_send_form_{peer_id}", clear_on_submit=True):
        draft = st.text_area(
            "Message",
            placeholder=f"Send an encrypted message to {peer_name}...",
            height=80,
            max_chars=4000,
            label_visibility="collapsed",
        )
        send_clicked = st.form_submit_button("Send Encrypted Message", type="primary")
        if send_clicked:
            if not draft.strip():
                st.warning("Please enter a message before sending.")
            elif not peer_pub_key:
                st.error("Recipient public key is unavailable.")
            else:
                try:
                    run_async(
                        client.send_e2ee_message(
                            token,
                            sender_id=viewer_id,
                            sender_public_key_b64=current_user["public_key_b64"],
                            recipient_id=peer_id,
                            recipient_public_key_b64=peer_pub_key,
                            plaintext=draft,
                        )
                    )
                    st.rerun()
                except ApiError as exc:
                    st.error(exc.message)
