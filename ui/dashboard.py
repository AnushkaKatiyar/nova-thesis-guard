"""Streamlit dashboard for Thesis Guard."""

from pathlib import Path
from typing import List

import streamlit as st

from agents.orchestrator import ThesisOrchestrator
from config.settings import settings
from ui.components import (
    inject_theme,
    render_hero,
    render_key_points,
    render_metric_card,
    render_named_links,
    render_publication_targets,
    render_section,
)
from utils.data_loader import load_sample_papers


def _flatten_actions(result: dict, cap: int = 8) -> List[str]:
    """Merge top action items from multiple analysis sections."""
    items = []
    items.extend(result.get("diagnostician", {}).get("gaps", []))
    items.extend(result.get("methodology", {}).get("notes", []))
    items.extend(result.get("ethics", {}).get("concerns", []))
    return items[:cap]


def run_dashboard() -> None:
    """Render and run the polished dashboard."""
    st.set_page_config(page_title=settings.app_name, layout="wide")
    inject_theme()

    render_hero(
        title=settings.app_name,
        subtitle="Evidence-backed thesis planning with live retrieval and Amazon Nova.",
    )

    use_mock = st.sidebar.toggle("Use Mock Nova", value=settings.use_mock_nova)
    st.sidebar.caption(f"Region: {settings.aws_region}")
    st.sidebar.caption(f"Model: {settings.nova_model_id}")

    papers = load_sample_papers(Path("data/sample_papers.json"))
    default_text = papers[0]["abstract"] if papers else "Describe your thesis idea."

    thesis_text = st.text_area("Thesis Topic or Draft", value=default_text, height=130)
    run_clicked = st.button("Generate Research Brief", use_container_width=True)

    if run_clicked:
        orchestrator = ThesisOrchestrator(
            use_mock_nova=use_mock,
            aws_region=settings.aws_region,
            model_id=settings.nova_model_id,
        )
        st.session_state["tg_result"] = orchestrator.analyze(thesis_text)

    if "tg_result" not in st.session_state:
        st.info("Enter a topic or draft and click Generate Research Brief.")
        return

    result = st.session_state["tg_result"]
    observer = result.get("observer", {})
    evidence = result.get("evidence", {})
    publication = result.get("publication", {})

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_metric_card("Papers", str(len(evidence.get("papers", []))))
    with m2:
        render_metric_card("Datasets", str(len(evidence.get("datasets", []))))
    with m3:
        render_metric_card("Standards", str(len(evidence.get("standards", []))))
    with m4:
        render_metric_card("Publication Targets", str(len(publication.get("targets", []))))

    tab_overview, tab_evidence, tab_analysis, tab_publish, tab_plan, tab_debug = st.tabs(
        ["Overview", "Evidence", "Analysis", "Publish", "Plan", "Debug"]
    )

    with tab_overview:
        st.subheader("Topic Understanding")
        st.write(observer.get("summary", ""))
        st.caption(
            f"Mode: {observer.get('input_mode', 'unknown')} | "
            f"Words: {observer.get('word_count', 0)}"
        )
        st.subheader("State of the Art Snapshot")
        st.write(evidence.get("state_of_art_summary", "No summary available."))
        render_key_points("Priority Actions", _flatten_actions(result))

    with tab_evidence:
        left, right = st.columns(2)
        with left:
            render_named_links("Literature Candidates", evidence.get("papers", []), name_key="title")
            render_named_links("Dataset Candidates", evidence.get("datasets", []), name_key="name")
        with right:
            render_named_links(
                "Safety and Standards References",
                evidence.get("standards", []),
                name_key="name",
            )
            render_key_points("Benchmark Snapshot", evidence.get("benchmark_snapshot", []))

    with tab_analysis:
        render_key_points("Likely Research Gaps", evidence.get("gap_hypotheses", []))
        render_key_points("Diagnostics", result.get("diagnostician", {}).get("gaps", []))
        render_key_points("Methodology Advice", result.get("methodology", {}).get("notes", []))
        render_key_points(
            "Ethics and Safety Considerations",
            result.get("ethics", {}).get("concerns", []),
        )

    with tab_publish:
        st.caption(f"Reference date: {publication.get('reference_date', 'N/A')}")
        render_publication_targets(
            "Conferences, Journals, and Workshops",
            publication.get("targets", []),
        )
        st.caption(str(publication.get("notes", "")))

    with tab_plan:
        st.subheader("Execution Plan")
        st.write(result.get("planner", {}).get("plan", "No plan generated."))

    with tab_debug:
        render_section("Raw Result", result)
