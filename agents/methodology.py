"""Methodology agent for method quality checks."""


class MethodologyAgent:
    """Performs lightweight method adequacy checks."""

    def _suggest_methods(self, text: str) -> list[str]:
        """Return broad method suggestions based on topic keywords."""
        lower = text.lower()
        suggestions = []

        if "localisation" in lower or "localization" in lower or "wifi" in lower:
            suggestions.append("Compare fingerprinting, trilateration, and sequence models.")
        if "forecast" in lower or "predict" in lower:
            suggestions.append("Benchmark statistical baselines against ML models.")
        if "image" in lower or "vision" in lower:
            suggestions.append("Use train/validation/test split and augmentation strategy.")
        if "nlp" in lower or "text" in lower or "language" in lower:
            suggestions.append("Define annotation quality and error analysis criteria.")

        if not suggestions:
            suggestions.append("Compare at least one baseline with one advanced method.")

        return suggestions

    def analyze(self, thesis_text: str) -> dict:
        """Return method-oriented notes."""
        text = thesis_text.strip()
        lower = text.lower()
        word_count = len(text.split())
        is_topic_only = word_count <= 15 and "." not in text

        notes = []
        if is_topic_only:
            notes.append("Start with a minimal experiment design: data, baseline, metric.")
            notes.extend(self._suggest_methods(text))
            notes.append("Select 2-3 measurable success metrics.")
            return {"notes": notes}

        if "dataset" in lower or "data" in lower:
            notes.append("Dataset reference detected.")
        else:
            notes.append("No dataset reference found.")

        if any(token in lower for token in ["evaluation", "metric", "accuracy", "f1"]):
            notes.append("Evaluation language detected.")
        else:
            notes.append("Add explicit evaluation metrics.")

        notes.extend(self._suggest_methods(text))
        return {"notes": notes}
