"""Post card component with like, comment, edit, and delete interactions."""

from __future__ import annotations

from typing import Any, Dict

import streamlit as st

from app.core.security import escape_html_text
from app.models.post import ALLOWED_CATEGORIES
from frontend.api_client import ApiError, IntraSocialClient, run_async
from frontend.components.styles import format_timestamp, render_avatar_html


def render_post_card(
    *,
    post: Dict[str, Any],
    current_user: Dict[str, Any],
    client: IntraSocialClient,
    token: str,
    on_mutate: callable,
) -> None:
    """Render an interactive post card with ownership-gated edit/delete, likes, and comments."""
    post_id = int(post["id"])
    is_owner = int(post["author_id"]) == int(current_user["id"])

    avatar_html = render_avatar_html(
        post.get("author_display_name", ""),
        post.get("author_username", ""),
        post.get("author_avatar_color", "#2563EB"),
    )
    author_name = escape_html_text(post.get("author_display_name", "Unknown"))
    author_user = escape_html_text(post.get("author_username", ""))
    dept = escape_html_text(post.get("author_department", ""))
    dept_segment = f" · {dept}" if dept else ""
    edited_tag = " · Edited" if post.get("is_edited") else ""
    timestamp = escape_html_text(format_timestamp(post.get("created_at", "")))
    category = escape_html_text(post.get("category", "General"))
    body = escape_html_text(post.get("content", ""))

    st.markdown(
        f"""
        <div class="intra-card">
            <div class="intra-card-header">
                {avatar_html}
                <div class="intra-meta">
                    <span class="intra-author">{author_name}</span>
                    <span class="intra-sub">@{author_user}{dept_segment} · {timestamp}{edited_tag}</span>
                </div>
                <span class="intra-badge">{category}</span>
            </div>
            <div class="intra-post-body">{body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    like_label = f"{'❤️' if post.get('liked_by_me') else '🤍'} {post.get('like_count', 0)}"
    comment_label = f"💬 {post.get('comment_count', 0)}"
    comments_open_key = f"comments_open_{post_id}"
    edit_open_key = f"edit_open_{post_id}"

    cols = st.columns([1.2, 1.3, 1.1, 1.1, 3.3])
    with cols[0]:
        if st.button(like_label, key=f"like_btn_{post_id}", use_container_width=True):
            try:
                res = run_async(client.toggle_like(token, post_id=post_id))
                post["liked_by_me"] = res["liked"]
                post["like_count"] = res["like_count"]
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)

    with cols[1]:
        if st.button(comment_label, key=f"comment_toggle_{post_id}", use_container_width=True):
            st.session_state[comments_open_key] = not st.session_state.get(comments_open_key, False)
            st.rerun()

    if is_owner:
        with cols[2]:
            if st.button("Edit", key=f"edit_btn_{post_id}", use_container_width=True):
                st.session_state[edit_open_key] = not st.session_state.get(edit_open_key, False)
                st.rerun()
        with cols[3]:
            if st.button("Delete", key=f"del_btn_{post_id}", use_container_width=True):
                try:
                    run_async(client.delete_post(token, post_id=post_id))
                    st.toast("Post deleted.")
                    on_mutate()
                    st.rerun()
                except ApiError as exc:
                    st.error(exc.message)

    if is_owner and st.session_state.get(edit_open_key, False):
        with st.form(key=f"edit_form_{post_id}"):
            cat_idx = (
                ALLOWED_CATEGORIES.index(post["category"])
                if post.get("category") in ALLOWED_CATEGORIES
                else 0
            )
            new_category = st.selectbox("Category", ALLOWED_CATEGORIES, index=cat_idx)
            new_content = st.text_area("Edit post", value=post.get("content", ""), max_chars=2000)
            save_col, cancel_col = st.columns(2)
            save_clicked = save_col.form_submit_button("Save Changes", type="primary")
            cancel_clicked = cancel_col.form_submit_button("Cancel")
            if save_clicked:
                try:
                    updated = run_async(
                        client.update_post(
                            token,
                            post_id=post_id,
                            content=new_content,
                            category=new_category,
                        )
                    )
                    post.update(updated)
                    st.session_state[edit_open_key] = False
                    st.toast("Post updated.")
                    st.rerun()
                except ApiError as exc:
                    st.error(exc.message)
            elif cancel_clicked:
                st.session_state[edit_open_key] = False
                st.rerun()

    if st.session_state.get(comments_open_key, False):
        with st.container(border=True):
            try:
                comments = run_async(client.list_comments(token, post_id=post_id))
            except ApiError as exc:
                st.error(exc.message)
                comments = []

            if not comments:
                st.caption("No comments yet. Start the conversation below.")
            else:
                for comment in comments:
                    c_id = int(comment["id"])
                    c_author = escape_html_text(comment.get("author_display_name", ""))
                    c_user = escape_html_text(comment.get("author_username", ""))
                    c_time = escape_html_text(format_timestamp(comment.get("created_at", "")))
                    c_text = escape_html_text(comment.get("content", ""))

                    c_cols = st.columns([6, 1])
                    with c_cols[0]:
                        st.markdown(
                            f"**{c_author}** `@{c_user}` · *{c_time}*  \n{c_text}"
                        )
                    with c_cols[1]:
                        if int(comment["author_id"]) == int(current_user["id"]):
                            if st.button("🗑️", key=f"del_comment_{c_id}", help="Delete comment"):
                                try:
                                    run_async(client.delete_comment(token, comment_id=c_id))
                                    post["comment_count"] = max(0, int(post.get("comment_count", 1)) - 1)
                                    st.rerun()
                                except ApiError as exc:
                                    st.error(exc.message)

            with st.form(key=f"add_comment_form_{post_id}", clear_on_submit=True):
                comment_input = st.text_input(
                    "Add a comment",
                    placeholder="Write a reply...",
                    max_chars=1000,
                    label_visibility="collapsed",
                )
                if st.form_submit_button("Post Comment"):
                    if not comment_input.strip():
                        st.warning("Comment cannot be empty.")
                    else:
                        try:
                            run_async(
                                client.add_comment(token, post_id=post_id, content=comment_input)
                            )
                            post["comment_count"] = int(post.get("comment_count", 0)) + 1
                            st.rerun()
                        except ApiError as exc:
                            st.error(exc.message)
