"""Ethics agent for basic ethical risk screening."""


class EthicsAgent:
    """Identifies obvious ethical considerations."""

    def analyze(self, thesis_text: str) -> dict:
        """Return context-sensitive ethics observations."""
        text = thesis_text.strip()
        lower = text.lower()
        concerns = []

        human_tokens = ["student", "patient", "user", "human", "person", "people"]
        sensitive_tokens = ["health", "finance", "location", "camera", "biometric"]

        if any(token in lower for token in human_tokens):
            concerns.append("Human-related data may require consent and privacy safeguards.")

        if any(token in lower for token in sensitive_tokens):
            concerns.append("Sensitive data handling should include anonymization and access controls.")

        if any(token in lower for token in ["ai", "ml", "machine learning", "model"]):
            concerns.append("Include a fairness and model failure analysis section.")

        if not concerns:
            concerns.append("No immediate ethics red flags from this short input.")

        return {"concerns": concerns}
