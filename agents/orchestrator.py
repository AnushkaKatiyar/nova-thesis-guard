"""Orchestrator that coordinates all thesis analysis agents."""

from typing import Dict, List, Optional

from agents.diagnostician import DiagnosticianAgent
from agents.ethics import EthicsAgent
from agents.evidence import EvidenceAgent
from agents.feasibility import FeasibilityAgent
from agents.methodology import MethodologyAgent
from agents.literature_survey import LiteratureSurveyAgent
from agents.observer import ObserverAgent
from agents.planner import PlannerAgent
from agents.publication import PublicationAgent
from nova.client import NovaClient


class ThesisOrchestrator:
    """Runs all agents and aggregates their outputs."""

    def __init__(
        self,
        use_mock_nova: bool = False,
        aws_region: Optional[str] = None,
        model_id: Optional[str] = None,
    ) -> None:
        """Create agent graph with a shared Nova client."""
        client = NovaClient(use_mock=use_mock_nova, region=aws_region, model_id=model_id)
        self.observer = ObserverAgent()
        self.evidence = EvidenceAgent(client=client)
        self.diagnostician = DiagnosticianAgent()
        self.feasibility = FeasibilityAgent()
        self.methodology = MethodologyAgent()
        self.literature_survey = LiteratureSurveyAgent(client=client)
        self.ethics = EthicsAgent()
        self.publication = PublicationAgent()
        self.planner = PlannerAgent(client=client)

    def analyze(
        self,
        thesis_text: str,
        user_inputs: Optional[Dict[str, List[Dict[str, str]]]] = None,
    ) -> dict:
        """Run full analysis pipeline."""
        evidence_report = self.evidence.analyze(thesis_text, user_inputs=user_inputs)

        survey_report = self.literature_survey.analyze(
            topic=str(evidence_report.get("topic") or thesis_text),
            papers=evidence_report.get("papers", []),
        )

        return {
            "observer": self.observer.analyze(thesis_text),
            "evidence": evidence_report,
            "literature_survey": survey_report,
            "diagnostician": self.diagnostician.analyze(thesis_text),
            "feasibility": self.feasibility.analyze(thesis_text),
            "methodology": self.methodology.analyze(thesis_text),
            "ethics": self.ethics.analyze(thesis_text),
            "publication": self.publication.analyze(thesis_text),
            "planner": self.planner.analyze(thesis_text, evidence=evidence_report),
        }
