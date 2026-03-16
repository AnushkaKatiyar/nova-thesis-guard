"""Reusable Streamlit UI components."""

from typing import Dict, List

import streamlit as st


def inject_theme() -> None:
    """Inject lightweight custom CSS for a polished dashboard."""
    st.markdown(
        """
        <style>
        .tg-hero {
            padding: 1.1rem 1.2rem;
            border-radius: 16px;
            color: #0f172a;
            background: linear-gradient(135deg, #dbeafe 0%, #e0f2fe 50%, #fef3c7 100%);
            border: 1px solid #cbd5e1;
            margin-bottom: 1rem;
        }
        .tg-hero h3 {
            margin: 0;
            font-size: 1.2rem;
        }
        .tg-metric {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 14px;
            padding: 0.9rem;
            min-height: 92px;
        }
        .tg-metric-label {
            color: #475569;
            font-size: 0.85rem;
        }
        .tg-metric-value {
            color: #0f172a;
            font-size: 1.45rem;
            font-weight: 700;
            line-height: 1.2;
        }
        .tg-card {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 14px;
            padding: 0.85rem 0.95rem;
            margin-bottom: 0.7rem;
        }
        .tg-card-title {
            font-weight: 600;
            margin-bottom: 0.35rem;
            color: #0f172a;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero(title: str, subtitle: str) -> None:
    """Render top banner section."""
    st.markdown(
        f"""
        <div class="tg-hero">
            <h3>{title}</h3>
            <div>{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_card(label: str, value: str) -> None:
    """Render compact metric card."""
    st.markdown(
        f"""
        <div class="tg-metric">
            <div class="tg-metric-label">{label}</div>
            <div class="tg-metric-value">{value}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_key_points(title: str, items: List[str], empty_text: str = "No items available.") -> None:
    """Render a titled bullet section."""
    st.subheader(title)
    if not items:
        st.info(empty_text)
        return
    for item in items:
        st.markdown(f"- {item}")


def render_named_links(title: str, rows: List[Dict[str, str]], name_key: str = "name") -> None:
    """Render references using compact cards."""
    st.subheader(title)
    if not rows:
        st.info("No records available.")
        return

    for row in rows:
        name = row.get(name_key, "Untitled")
        source = row.get("source", "")
        url = row.get("url", "")
        notes = row.get("notes", "") or row.get("summary", "")

        title_text = name
        if source:
            title_text += f" ({source})"

        st.markdown('<div class="tg-card">', unsafe_allow_html=True)
        st.markdown(f'<div class="tg-card-title">{title_text}</div>', unsafe_allow_html=True)
        if notes:
            st.caption(notes)
        if url:
            st.markdown(f"[Open source]({url})")
        st.markdown("</div>", unsafe_allow_html=True)


def render_publication_targets(title: str, rows: List[Dict[str, object]]) -> None:
    """Render publication targets with deadlines and countdowns."""
    st.subheader(title)
    if not rows:
        st.info("No publication targets available.")
        return

    for row in rows:
        name = str(row.get("name", "Untitled"))
        venue_type = str(row.get("type", "venue")).title()
        deadline = str(row.get("deadline", "Unknown"))
        cycle = str(row.get("target_cycle", "Unknown"))
        status = str(row.get("status", "Unknown"))
        days_remaining = row.get("days_remaining")
        url = str(row.get("url", ""))
        notes = str(row.get("notes", ""))

        st.markdown('<div class="tg-card">', unsafe_allow_html=True)
        st.markdown(
            f'<div class="tg-card-title">{name} ({venue_type})</div>',
            unsafe_allow_html=True,
        )
        if days_remaining is None:
            st.write(f"Deadline: **{deadline}** | Cycle: **{cycle}** | Status: **{status}**")
        else:
            st.write(
                f"Deadline: **{deadline}** | Days left: **{days_remaining}** | "
                f"Target cycle: **{cycle}** | Status: **{status}**"
            )
        if notes:
            st.caption(notes)
        if url:
            st.markdown(f"[Official page]({url})")
        st.markdown("</div>", unsafe_allow_html=True)


def render_section(title: str, payload: dict) -> None:
    """Render expandable raw JSON debug section."""
    with st.expander(title, expanded=False):
        st.json(payload)
