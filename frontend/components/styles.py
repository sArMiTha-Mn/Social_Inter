"""Modern, clean, mobile-friendly CSS and safe HTML rendering helpers."""

from __future__ import annotations

from datetime import datetime
import streamlit as st

from app.core.security import escape_html_text


def inject_global_styles() -> None:
    """Inject responsive, professional CSS styling into the Streamlit page."""
    st.markdown(
        """
        <style>
        /* Layout & typography */
        .block-container {
            max-width: 960px;
            padding-top: 1.5rem;
            padding-bottom: 3rem;
        }
        @media (max-width: 640px) {
            .block-container {
                padding-left: 0.75rem;
                padding-right: 0.75rem;
                padding-top: 1rem;
            }
        }

        /* Header banner */
        .intra-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0.9rem 1.2rem;
            border-radius: 12px;
            background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
            color: #F8FAFC;
            margin-bottom: 1.1rem;
            border: 1px solid #334155;
        }
        .intra-brand {
            font-size: 1.25rem;
            font-weight: 700;
            letter-spacing: -0.02em;
        }
        .intra-subtitle {
            font-size: 0.82rem;
            color: #94A3B8;
        }

        /* Cards & avatars */
        .intra-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 1rem 1.15rem;
            margin-bottom: 0.65rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }
        @media (prefers-color-scheme: dark) {
            .intra-card {
                background: #1E293B;
                border-color: #334155;
                color: #F1F5F9;
            }
        }
        .intra-card-header {
            display: flex;
            align-items: center;
            gap: 0.75rem;
            margin-bottom: 0.6rem;
            flex-wrap: wrap;
        }
        .intra-avatar {
            width: 38px;
            height: 38px;
            border-radius: 50%;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            color: #FFFFFF;
            font-weight: 700;
            font-size: 0.88rem;
            flex-shrink: 0;
        }
        .intra-meta {
            display: flex;
            flex-direction: column;
            line-height: 1.25;
        }
        .intra-author {
            font-weight: 600;
            font-size: 0.96rem;
        }
        .intra-sub {
            font-size: 0.78rem;
            color: #64748B;
        }
        .intra-badge {
            display: inline-block;
            padding: 0.16rem 0.55rem;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 600;
            background: #EFF6FF;
            color: #1D4ED8;
            border: 1px solid #BFDBFE;
            margin-left: auto;
        }
        .intra-post-body {
            font-size: 0.96rem;
            line-height: 1.55;
            white-space: pre-wrap;
            word-break: break-word;
            margin-top: 0.35rem;
        }

        /* Chat bubbles */
        .chat-row {
            display: flex;
            margin-bottom: 0.55rem;
        }
        .chat-row.mine {
            justify-content: flex-end;
        }
        .chat-row.theirs {
            justify-content: flex-start;
        }
        .chat-bubble {
            max-width: 78%;
            padding: 0.65rem 0.9rem;
            border-radius: 14px;
            font-size: 0.92rem;
            line-height: 1.45;
            word-break: break-word;
            white-space: pre-wrap;
        }
        .chat-bubble.mine {
            background: #2563EB;
            color: #FFFFFF;
            border-bottom-right-radius: 4px;
        }
        .chat-bubble.theirs {
            background: #F1F5F9;
            color: #0F172A;
            border: 1px solid #E2E8F0;
            border-bottom-left-radius: 4px;
        }
        .chat-time {
            font-size: 0.7rem;
            opacity: 0.75;
            margin-top: 0.25rem;
        }
        .e2ee-pill {
            display: inline-block;
            font-size: 0.75rem;
            font-weight: 600;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            background: #ECFDF5;
            color: #047857;
            border: 1px solid #A7F3D0;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def format_timestamp(iso_str: str) -> str:
    """Format an ISO UTC timestamp into a clean human-readable local time string."""
    try:
        dt = datetime.fromisoformat(iso_str)
        local_dt = dt.astimezone()
        return local_dt.strftime("%b %d, %Y · %I:%M %p")
    except ValueError:
        return iso_str


def compute_initials(display_name: str, username: str) -> str:
    parts = [p for p in display_name.split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    if parts:
        return parts[0][:2].upper()
    return username[:2].upper()


def render_avatar_html(display_name: str, username: str, color: str) -> str:
    initials = escape_html_text(compute_initials(display_name, username))
    safe_color = escape_html_text(color if color.startswith("#") else "#2563EB")
    return f'<div class="intra-avatar" style="background:{safe_color};">{initials}</div>'
