"""Pydantic request/response schemas for Thesis Guard API."""

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class UserEntry(BaseModel):
    """Generic user-provided evidence entry."""

    name: Optional[str] = ""
    title: Optional[str] = ""
    source: Optional[str] = "User Added"
    url: Optional[str] = ""
    notes: Optional[str] = ""
    summary: Optional[str] = ""
    year: Optional[str] = ""


class UserInputs(BaseModel):
    """Container for optional user-provided research items."""

    papers: List[UserEntry] = Field(default_factory=list)
    datasets: List[UserEntry] = Field(default_factory=list)
    standards: List[UserEntry] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    """Analyze API request body."""

    thesis_text: str
    use_mock_nova: bool = True
    maturity_mode: str = "proposal"
    strict_evidence_mode: bool = False
    pinned_sources: List[str] = Field(default_factory=list)
    focus: str = ""
    run_name: str = "Run"
    project_id: Optional[str] = None
    target_venue: str = ""
    user_inputs: UserInputs = Field(default_factory=UserInputs)


class RefineRequest(BaseModel):
    """Section-level refinement request."""

    section: str
    action: str
    instruction: str = ""
    current_text: str
    thesis_text: str
    use_mock_nova: bool = True


class CommentRequest(BaseModel):
    """Comment payload for collaboration."""

    project_id: str
    run_id: Optional[str] = None
    section: str
    text: str
    author: str = "user"


class PinRequest(BaseModel):
    """Pinned source update payload."""

    project_id: str
    pinned_sources: List[str] = Field(default_factory=list)


class ProjectCreateRequest(BaseModel):
    """Project creation payload."""

    title: str = "Untitled Project"


class RefineResponse(BaseModel):
    """Section-level refinement response."""

    refined_text: str


class AnalyzeResponse(BaseModel):
    """Analyze response contract for frontend."""

    project_id: str
    run_id: str
    result: Dict[str, object]
