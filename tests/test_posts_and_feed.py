"""Integration tests for posts, ownership decorators, likes, comments, and feed generator."""

from __future__ import annotations

import httpx
import pytest

from tests.test_auth_and_access import register_user


@pytest.mark.asyncio
async def test_post_crud_and_ownership_enforcement(api_client: httpx.AsyncClient) -> None:
    alice = await register_user(api_client, "alice", "alice@lan.local", display_name="Alice")
    bob = await register_user(api_client, "bob", "bob@lan.local", display_name="Bob")

    alice_headers = {"Authorization": f"Bearer {alice['access_token']}"}
    bob_headers = {"Authorization": f"Bearer {bob['access_token']}"}

    # Alice creates a post
    create_resp = await api_client.post(
        "/api/v1/posts",
        headers=alice_headers,
        json={"content": "Server maintenance tonight at 8 PM.", "category": "Announcement"},
    )
    assert create_resp.status_code == 201
    post_id = create_resp.json()["id"]

    # Bob is forbidden from editing or deleting Alice's post
    bob_edit = await api_client.patch(
        f"/api/v1/posts/{post_id}",
        headers=bob_headers,
        json={"content": "Hacked!", "category": "General"},
    )
    assert bob_edit.status_code == 403

    bob_del = await api_client.delete(f"/api/v1/posts/{post_id}", headers=bob_headers)
    assert bob_del.status_code == 403

    # Bob can like and comment on Alice's post
    like_resp = await api_client.post(f"/api/v1/posts/{post_id}/like", headers=bob_headers)
    assert like_resp.status_code == 200
    assert like_resp.json()["liked"] is True
    assert like_resp.json()["like_count"] == 1

    comment_resp = await api_client.post(
        f"/api/v1/posts/{post_id}/comments",
        headers=bob_headers,
        json={"content": "Thanks for the heads-up!"},
    )
    assert comment_resp.status_code == 201
    comment_id = comment_resp.json()["id"]

    # Alice cannot delete Bob's comment
    alice_del_comment = await api_client.delete(
        f"/api/v1/posts/comments/{comment_id}",
        headers=alice_headers,
    )
    assert alice_del_comment.status_code == 403

    # Alice can edit and delete her own post
    alice_edit = await api_client.patch(
        f"/api/v1/posts/{post_id}",
        headers=alice_headers,
        json={"content": "Server maintenance moved to 9 PM.", "category": "Announcement"},
    )
    assert alice_edit.status_code == 200
    assert alice_edit.json()["is_edited"] is True

    alice_del = await api_client.delete(f"/api/v1/posts/{post_id}", headers=alice_headers)
    assert alice_del.status_code == 204


@pytest.mark.asyncio
async def test_feed_generator_batch_pagination(api_client: httpx.AsyncClient) -> None:
    alice = await register_user(api_client, "alice_feed", "af@lan.local", display_name="Alice Feed")
    headers = {"Authorization": f"Bearer {alice['access_token']}"}

    for idx in range(1, 8):
        resp = await api_client.post(
            "/api/v1/posts",
            headers=headers,
            json={"content": f"Update #{idx}", "category": "General"},
        )
        assert resp.status_code == 201

    # Batch 1 (size 3)
    page1 = (await api_client.get("/api/v1/posts", headers=headers, params={"batch_size": 3})).json()
    assert len(page1["items"]) == 3
    assert page1["has_more"] is True
    assert [p["content"] for p in page1["items"]] == ["Update #7", "Update #6", "Update #5"]

    # Batch 2 (size 3)
    page2 = (
        await api_client.get(
            "/api/v1/posts",
            headers=headers,
            params={"batch_size": 3, "cursor_id": page1["next_cursor"]},
        )
    ).json()
    assert len(page2["items"]) == 3
    assert page2["has_more"] is True
    assert [p["content"] for p in page2["items"]] == ["Update #4", "Update #3", "Update #2"]

    # Batch 3 (remaining 1)
    page3 = (
        await api_client.get(
            "/api/v1/posts",
            headers=headers,
            params={"batch_size": 3, "cursor_id": page2["next_cursor"]},
        )
    ).json()
    assert len(page3["items"]) == 1
    assert page3["has_more"] is False
    assert page3["items"][0]["content"] == "Update #1"
