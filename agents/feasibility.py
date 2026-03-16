"""Feasibility agent for scope sanity checks."""


class FeasibilityAgent:
    """Estimates whether proposed work appears feasible."""

    def analyze(self, thesis_text: str) -> dict:
        """Return a basic feasibility assessment."""
        text = thesis_text.strip()
        word_count = len(text.split())
        is_topic_only = word_count <= 15 and "." not in text

        if is_topic_only:
            verdict = "Topic is feasible, but scope is undefined. Add dataset, method, and timeline."
            confidence = "low"
        elif word_count < 120:
            verdict = "Potentially feasible; add implementation constraints and milestones."
            confidence = "medium"
        elif word_count < 500:
            verdict = "Scope appears manageable for a single thesis project."
            confidence = "high"
        else:
            verdict = "Scope may be broad; consider narrowing milestones."
            confidence = "medium"

        return {"verdict": verdict, "confidence": confidence}
