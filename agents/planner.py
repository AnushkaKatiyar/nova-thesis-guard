"""Planner agent for next-step recommendations."""

from typing import Dict, Optional

from nova.client import NovaClient


class PlannerAgent:
    """Generates a short action plan using Nova client."""

    def __init__(self, client: Optional[NovaClient] = None) -> None:
        """Initialize planner with a client (mock by default)."""
        self.client = client or NovaClient(use_mock=True)

    def analyze(self, thesis_text: str, evidence: Optional[Dict[str, object]] = None) -> dict:
        """Return a practical plan grounded in retrieved evidence."""
        text = thesis_text.strip()
        word_count = len(text.split())
        is_topic_only = word_count <= 15 and "." not in text

        evidence_topic = ""
        evidence_gaps = ""
        if evidence:
            evidence_topic = str(evidence.get("topic", ""))
            evidence_gaps = ", ".join(evidence.get("gap_hypotheses", [])[:3])

        if is_topic_only:
            prompt = (
                "Create a 5-step thesis kickoff plan for this topic: "
                f"{text}. Include literature review strategy, dataset plan, baseline and SOTA methods, "
                "evaluation metrics, and expected contribution."
            )
        else:
            prompt = (
                "Create a 5-step thesis improvement plan using this draft: "
                f"{text[:500]}."
            )

        if evidence_topic:
            prompt += f" Evidence topic: {evidence_topic}."
        if evidence_gaps:
            prompt += f" Prior work gaps: {evidence_gaps}."

        plan = self.client.reason(prompt, system="planner")
        return {"plan": plan}
