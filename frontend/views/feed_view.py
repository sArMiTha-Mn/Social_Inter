"""Social feed view featuring post creation, filters, and generator-based batch loading."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import streamlit as st

from app.config import get_settings
from app.models.post import ALLOWED_CATEGORIES
from frontend.api_client import ApiError, IntraSocialClient, run_async
from frontend.components.post_card import render_post_card


def _reset_feed_cache() -> None:
    """Reset loaded feed batches so the generator restarts from the newest post."""
    st.session_state["feed_posts"] = []
    st.session_state["feed_next_cursor"] = None
    st.session_state["feed_has_more"] = True
    st.session_state["feed_initialized"] = False


def render_feed_view(client: IntraSocialClient, token: str, current_user: Dict[str, Any]) -> None:
    """Render the interactive social media feed."""
    settings = get_settings()
    batch_size = settings.default_feed_batch_size

    # Post Composer
    with st.container(border=True):
        st.markdown("**Share an update with your LAN team**")
        with st.form("create_post_form", clear_on_submit=True):
            content = st.text_area(
                "Post content",
                placeholder="What's happening on the team today?",
                height=95,
                max_chars=2000,
                label_visibility="collapsed",
            )
            c1, c2 = st.columns([2, 1])
            category = c1.selectbox("Category", ALLOWED_CATEGORIES, label_visibility="collapsed")
            publish = c2.form_submit_button("Publish Post", type="primary", use_container_width=True)
            if publish:
                if not content.strip():
                    st.warning("Write something before publishing.")
                else:
                    try:
                        run_async(client.create_post(token, content=content, category=category))
                        _reset_feed_cache()
                        st.toast("Post published.")
                        st.rerun()
                    except ApiError as exc:
                        st.error(exc.message)

    # Filter & Search Controls
    author_filter_id: Optional[int] = st.session_state.get("feed_author_filter_id")
    author_filter_name: Optional[str] = st.session_state.get("feed_author_filter_name")

    if author_filter_id is not None:
        info_col, clear_col = st.columns([4, 1])
        info_col.info(f"Showing posts by **{author_filter_name or f'User #{author_filter_id}'}**")
        if clear_col.button("Show All", use_container_width=True):
            st.session_state["feed_author_filter_id"] = None
            st.session_state["feed_author_filter_name"] = None
            _reset_feed_cache()
            st.rerun()

    f1, f2, f3 = st.columns([2, 2.5, 1])
    selected_cat = f1.selectbox(
        "Filter by category",
        ["All", *ALLOWED_CATEGORIES],
        key="feed_category_select",
        label_visibility="collapsed",
    )
    search_query = f2.text_input(
        "Search posts",
        placeholder="Search posts or authors...",
        key="feed_search_input",
        label_visibility="collapsed",
    )
    if f3.button("↻ Refresh", use_container_width=True):
        _reset_feed_cache()
        st.rerun()

    filter_sig = f"{selected_cat}|{search_query.strip()}|{author_filter_id}"
    if st.session_state.get("feed_filter_sig") != filter_sig:
        st.session_state["feed_filter_sig"] = filter_sig
        _reset_feed_cache()

    # Load first batch from generator if not initialized
    if not st.session_state.get("feed_initialized", False):
        try:
            gen = client.iter_feed_batches(
                token,
                batch_size=batch_size,
                category=selected_cat,
                search_query=search_query.strip() or None,
                author_id=author_filter_id,
            )
            first_batch = next(gen, {"items": [], "next_cursor": None, "has_more": False})
            gen.close()
            st.session_state["feed_posts"] = first_batch["items"]
            st.session_state["feed_next_cursor"] = first_batch["next_cursor"]
            st.session_state["feed_has_more"] = first_batch["has_more"]
            st.session_state["feed_initialized"] = True
        except ApiError as exc:
            st.error(exc.message)
            return

    posts: List[Dict[str, Any]] = st.session_state.get("feed_posts", [])

    # Near-real-time new-post indicator fragment (checks latest ID without interrupting forms)
    @st.fragment(run_every="10s")
    def live_feed_check() -> None:
        try:
            peek = run_async(
                client.get_feed_page(
                    token,
                    batch_size=1,
                    category=selected_cat,
                    search_query=search_query.strip() or None,
                    author_id=author_filter_id,
                )
            )
            latest_items = peek.get("items", [])
            if latest_items:
                newest_remote_id = int(latest_items[0]["id"])
                newest_local_id = int(posts[0]["id"]) if posts else 0
                if newest_remote_id > newest_local_id:
                    if st.button("🔔 New updates available — Click to load latest posts", type="secondary", use_container_width=True):
                        _reset_feed_cache()
                        st.rerun(scope="app")
        except ApiError:
            pass

    live_feed_check()

    if not posts:
        st.info("No posts match the current filter. Be the first to post!")
        return

    for post in posts:
        render_post_card(
            post=post,
            current_user=current_user,
            client=client,
            token=token,
            on_mutate=_reset_feed_cache,
        )

    # Generator-powered pagination button for subsequent batches
    if st.session_state.get("feed_has_more", False):
        if st.button("Load Older Posts", use_container_width=True):
            try:
                gen = client.iter_feed_batches(
                    token,
                    batch_size=batch_size,
                    start_cursor=st.session_state.get("feed_next_cursor"),
                    category=selected_cat,
                    search_query=search_query.strip() or None,
                    author_id=author_filter_id,
                )
                next_batch = next(gen, {"items": [], "next_cursor": None, "has_more": False})
                gen.close()
                existing_ids = {int(p["id"]) for p in posts}
                for item in next_batch["items"]:
                    if int(item["id"]) not in existing_ids:
                        posts.append(item)
                st.session_state["feed_posts"] = posts
                st.session_state["feed_next_cursor"] = next_batch["next_cursor"]
                st.session_state["feed_has_more"] = next_batch["has_more"]
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)
