"""Observer agent for quick thesis context extraction."""


class ObserverAgent:
    """Extracts high-level context from the thesis draft."""

    def analyze(self, thesis_text: str) -> dict:
        """Return observations that adapt to topic-only or full-draft input."""
        text = thesis_text.strip()
        word_count = len(text.split())
        is_topic_only = word_count <= 15 and "." not in text

        if is_topic_only:
            summary = "Topic captured. Expand it into a full research framing."
        else:
            summary = "Initial draft context captured."

        return {
            "summary": summary,
            "word_count": word_count,
            "input_mode": "topic" if is_topic_only else "draft",
            "has_problem_statement": any(
                token in text.lower() for token in ["problem", "challenge", "gap"]
            ),
        }
