"""Pipeline helpers for thesis analysis flow."""

from typing import Dict, List, Optional

from agents.orchestrator import ThesisOrchestrator


def run_thesis_flow(
    thesis_text: str,
    use_mock_nova: bool = False,
    aws_region: Optional[str] = None,
    model_id: Optional[str] = None,
    user_inputs: Optional[Dict[str, List[Dict[str, str]]]] = None,
) -> dict:
    """Execute the thesis orchestration flow."""
    orchestrator = ThesisOrchestrator(
        use_mock_nova=use_mock_nova,
        aws_region=aws_region,
        model_id=model_id,
    )
    return orchestrator.analyze(thesis_text, user_inputs=user_inputs)
