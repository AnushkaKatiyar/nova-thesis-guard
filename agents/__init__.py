"""Agent package exports for Thesis Guard."""

from agents.dataset_interpreter import DatasetInterpretationAgent
from agents.diagnostician import DiagnosticianAgent
from agents.ethics import EthicsAgent
from agents.evidence import EvidenceAgent
from agents.feasibility import FeasibilityAgent
from agents.methodology import MethodologyAgent
from agents.literature_survey import LiteratureSurveyAgent
from agents.observer import ObserverAgent
from agents.orchestrator import ThesisOrchestrator
from agents.planner import PlannerAgent
from agents.publication import PublicationAgent

__all__ = [
    "ObserverAgent",
    "EvidenceAgent",
    "DatasetInterpretationAgent",
    "DiagnosticianAgent",
    "FeasibilityAgent",
    "MethodologyAgent",
    "LiteratureSurveyAgent",
    "EthicsAgent",
    "PublicationAgent",
    "PlannerAgent",
    "ThesisOrchestrator",
]
