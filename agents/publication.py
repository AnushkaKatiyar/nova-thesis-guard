"""Publication targeting agent for venues and timelines."""

from utils.publication_advisor import PublicationAdvisor


class PublicationAgent:
    """Recommends publication targets with date-aware timelines."""

    def __init__(self) -> None:
        """Create publication advisor."""
        self.advisor = PublicationAdvisor()

    def analyze(self, thesis_text: str) -> dict:
        """Return publication recommendation report."""
        return self.advisor.recommend(thesis_text)
