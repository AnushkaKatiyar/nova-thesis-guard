"""Diagnostician agent for risk and gap detection."""


class DiagnosticianAgent:
    """Finds obvious issues in the provided thesis text."""

    def analyze(self, thesis_text: str) -> dict:
        """Return a minimal diagnostic report."""
        text = thesis_text.strip()
        lower = text.lower()
        word_count = len(text.split())
        is_topic_only = word_count <= 15 and "." not in text

        gaps = []
        if is_topic_only:
            gaps.append("Add a one-sentence research problem statement.")
            gaps.append("Define target users/context and expected outcome.")
            gaps.append("List 2-3 candidate methods to compare.")
            return {"gaps": gaps}

        if "method" not in lower:
            gaps.append("Method section appears unclear or missing.")
        if "result" not in lower and "evaluation" not in lower:
            gaps.append("Result and evaluation framing is not explicit.")
        if "objective" not in lower and "goal" not in lower:
            gaps.append("Research objective is not clearly stated.")
        if not gaps:
            gaps.append("No critical structural gaps detected in this quick pass.")
        return {"gaps": gaps}
