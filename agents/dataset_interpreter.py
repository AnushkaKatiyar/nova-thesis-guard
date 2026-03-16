"""Dataset interpretation agent for filtering and explaining dataset matches."""

from __future__ import annotations

import re
from typing import Dict, List, Tuple


class DatasetInterpretationAgent:
    """Interprets whether concrete datasets actually fit the thesis query."""

    _stop_words = {
        "the",
        "and",
        "for",
        "with",
        "from",
        "using",
        "into",
        "that",
        "this",
        "how",
        "can",
        "will",
        "would",
        "should",
        "could",
        "what",
        "which",
        "when",
        "where",
        "minimal",
        "human",
        "solve",
        "complex",
        "multi",
        "step",
        "problems",
        "problem",
        "system",
        "systems",
        "data",
        "dataset",
        "datasets",
    }

    _benchmark_topic_terms = {
        "agent",
        "agents",
        "autonomous",
        "coordination",
        "multi-agent",
        "reasoning",
        "planner",
        "planning",
        "workflow",
        "tool",
        "tools",
        "supervision",
        "orchestration",
        "task",
        "tasks",
        "benchmark",
        "benchmarks",
        "environment",
        "environments",
    }

    _benchmark_dataset_terms = {
        "agent",
        "agents",
        "tool",
        "tools",
        "reasoning",
        "planning",
        "benchmark",
        "task",
        "tasks",
        "instruction",
        "dialog",
        "code",
        "web",
        "math",
        "environment",
        "simulation",
        "multi-agent",
    }

    _biomedical_terms = {
        "cancer",
        "tumor",
        "breast",
        "lung",
        "medical",
        "patient",
        "clinic",
        "clinical",
        "disease",
        "diagnosis",
        "mri",
        "ct",
        "xray",
        "radiology",
    }

    def analyze(
        self,
        thesis_text: str,
        topic: str,
        datasets: List[Dict[str, str]],
    ) -> Dict[str, object]:
        """Filter live datasets and explain whether concrete datasets are appropriate."""
        if not datasets:
            return {
                "datasets": [],
                "summary": "No concrete datasets were retrieved.",
                "prefers_benchmarks": self._prefers_benchmarks(thesis_text, topic),
            }

        topic_tokens = self._meaningful_tokens(f"{thesis_text} {topic}")
        prefers_benchmarks = self._prefers_benchmarks(thesis_text, topic)
        topic_biomedical = bool(topic_tokens.intersection(self._biomedical_terms))

        scored: List[Tuple[float, Dict[str, str]]] = []
        for dataset in datasets:
            score, reason = self._score_dataset(
                dataset=dataset,
                topic_tokens=topic_tokens,
                prefers_benchmarks=prefers_benchmarks,
                topic_biomedical=topic_biomedical,
            )
            if score < 0.24:
                continue
            normalized = dict(dataset)
            normalized["interpretation_note"] = reason
            normalized["interpretation_score"] = round(score, 3)
            scored.append((score, normalized))

        scored.sort(key=lambda item: (item[0], len(str(item[1].get("url") or ""))), reverse=True)
        filtered = [item[1] for item in scored]

        if filtered:
            summary = (
                "Concrete datasets passed a topic-fit interpretation check."
                if not prefers_benchmarks
                else "Showing only concrete datasets that still appear relevant for this benchmark-oriented topic."
            )
        elif prefers_benchmarks:
            summary = (
                "This topic is benchmark- or environment-oriented; generic public datasets were rejected as poor fits."
            )
        else:
            summary = "Retrieved datasets were rejected as weak matches for the query."

        return {
            "datasets": filtered,
            "summary": summary,
            "prefers_benchmarks": prefers_benchmarks,
        }

    def _score_dataset(
        self,
        dataset: Dict[str, str],
        topic_tokens: set[str],
        prefers_benchmarks: bool,
        topic_biomedical: bool,
    ) -> Tuple[float, str]:
        """Score dataset-topic fit with simple domain-aware rules."""
        text = " ".join(
            [
                str(dataset.get("name") or ""),
                str(dataset.get("title") or ""),
                str(dataset.get("notes") or ""),
                str(dataset.get("summary") or ""),
                str(dataset.get("url") or ""),
            ]
        ).lower()
        dataset_tokens = self._meaningful_tokens(text)
        overlap = topic_tokens.intersection(dataset_tokens)
        score = 0.0
        reasons: List[str] = []

        if overlap:
            score += min(0.55, 0.12 * len(overlap))
            reasons.append(f"matched terms: {', '.join(sorted(list(overlap))[:4])}")

        if prefers_benchmarks:
            benchmark_overlap = dataset_tokens.intersection(self._benchmark_dataset_terms)
            if benchmark_overlap:
                score += min(0.35, 0.1 * len(benchmark_overlap))
                reasons.append("contains benchmark/task language")
            else:
                score -= 0.35

        dataset_biomedical = bool(dataset_tokens.intersection(self._biomedical_terms))
        if dataset_biomedical and not topic_biomedical:
            score -= 0.55
            reasons.append("biomedical dataset conflicts with non-biomedical topic")

        source = str(dataset.get("source") or "").lower()
        if source in {"openml", "hugging face datasets", "papers with code", "data.gov", "zenodo"}:
            score += 0.05

        if re.fullmatch(r"bng\(.+\)", str(dataset.get("name") or "").lower()):
            score -= 0.2
            reasons.append("synthetic benchmark variant without clear query match")

        note = "; ".join(reasons) if reasons else "weak lexical match only"
        return score, note

    def _prefers_benchmarks(self, thesis_text: str, topic: str) -> bool:
        """Detect topics that likely need tasks/environments more than datasets."""
        tokens = self._meaningful_tokens(f"{thesis_text} {topic}")
        return bool(tokens.intersection(self._benchmark_topic_terms))

    def _meaningful_tokens(self, text: str) -> set[str]:
        """Extract low-noise tokens for topic matching."""
        raw = re.findall(r"[a-zA-Z][a-zA-Z0-9-]{2,}", str(text or "").lower())
        return {tok for tok in raw if tok not in self._stop_words}
