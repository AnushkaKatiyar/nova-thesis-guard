"""FastAPI backend for Thesis Guard."""

from __future__ import annotations

from typing import Dict

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from agents.orchestrator import ThesisOrchestrator
from backend.feature_builder import (
    apply_evidence_controls,
    build_citation_writer,
    build_evaluation_assistant,
    build_publication_strategy,
    build_structured_sections,
    compute_trust_report,
    refine_section,
)
from backend.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    CommentRequest,
    PinRequest,
    ProjectCreateRequest,
    RefineRequest,
    RefineResponse,
)
from backend.store import (
    add_comment,
    ensure_project,
    get_project,
    list_projects,
    save_run,
    update_pinned_sources,
)
from config.settings import settings
from nova.client import NovaClient


app = FastAPI(title="Thesis Guard API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> Dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}


@app.post("/api/projects")
def create_project(payload: ProjectCreateRequest) -> Dict[str, str]:
    """Create a new project."""
    project_id = ensure_project(project_id=None, title=payload.title)
    return {"project_id": project_id}


@app.get("/api/projects")
def projects_list() -> Dict[str, object]:
    """List all projects."""
    return {"projects": list_projects()}


@app.get("/api/projects/{project_id}")
def project_detail(project_id: str) -> Dict[str, object]:
    """Fetch full project details."""
    try:
        return get_project(project_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/comments")
def comments_add(payload: CommentRequest) -> Dict[str, object]:
    """Add collaboration comment."""
    try:
        comment = add_comment(
            project_id=payload.project_id,
            run_id=payload.run_id,
            section=payload.section,
            text=payload.text,
            author=payload.author,
        )
        return {"comment": comment}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/pins")
def pins_update(payload: PinRequest) -> Dict[str, object]:
    """Update pinned sources for a project."""
    try:
        return update_pinned_sources(payload.project_id, payload.pinned_sources)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/refine", response_model=RefineResponse)
def refine(payload: RefineRequest) -> RefineResponse:
    """Refine a specific section with user feedback."""
    client = NovaClient(use_mock=payload.use_mock_nova, region=settings.aws_region, model_id=settings.nova_model_id)
    refined = refine_section(
        client=client,
        section=payload.section,
        action=payload.action,
        instruction=payload.instruction,
        current_text=payload.current_text,
        thesis_text=payload.thesis_text,
    )
    return RefineResponse(refined_text=refined)


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze(payload: AnalyzeRequest) -> AnalyzeResponse:
    """Run thesis analysis with optional user-provided evidence."""
    orchestrator = ThesisOrchestrator(
        use_mock_nova=payload.use_mock_nova,
        aws_region=settings.aws_region,
        model_id=settings.nova_model_id,
    )

    if hasattr(payload.user_inputs, "model_dump"):
        user_inputs = payload.user_inputs.model_dump()
    else:
        user_inputs = payload.user_inputs.dict()

    raw_result = orchestrator.analyze(payload.thesis_text, user_inputs=user_inputs)

    enhanced = dict(raw_result)
    enhanced["structured"] = build_structured_sections(raw_result, payload.maturity_mode, thesis_text=payload.thesis_text)
    enhanced["evaluation_assistant"] = build_evaluation_assistant(raw_result, payload.maturity_mode)
    enhanced["publication_strategy"] = build_publication_strategy(raw_result, payload.target_venue)
    enhanced["citation_writer"] = build_citation_writer(raw_result)
    enhanced["trust"] = compute_trust_report(raw_result)

    enhanced = apply_evidence_controls(
        result=enhanced,
        strict_mode=payload.strict_evidence_mode,
        pinned_sources=payload.pinned_sources,
    )

    project_id = ensure_project(payload.project_id, title=payload.thesis_text[:80] or "Untitled Project")
    run = save_run(project_id=project_id, run_name=payload.run_name, payload=payload.model_dump(), result=enhanced)

    return AnalyzeResponse(project_id=project_id, run_id=run["id"], result=enhanced)
