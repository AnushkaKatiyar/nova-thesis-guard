"""Nova client with Amazon Bedrock integration and mock fallback."""

import hashlib
import re
from typing import Optional


class NovaClient:
    """Simple Nova client abstraction for real and mock reasoning."""

    def __init__(
        self,
        use_mock: bool = True,
        region: Optional[str] = None,
        model_id: Optional[str] = None,
    ) -> None:
        """Initialize client mode and Bedrock runtime client."""
        self.use_mock = use_mock
        self.region = region or "us-east-1"
        self.model_id = model_id or "us.amazon.nova-lite-v1:0"
        self._runtime = None

        if not self.use_mock:
            try:
                import boto3
                from botocore.config import Config
            except ImportError as exc:
                raise ImportError(
                    "boto3 is required for Amazon Nova mode. "
                    "Install with: pip install -r requirements.txt"
                ) from exc

            self._runtime = boto3.client(
                "bedrock-runtime",
                region_name=self.region,
                config=Config(read_timeout=3600, retries={"max_attempts": 2}),
            )

    def reason(self, prompt: str, system: Optional[str] = None) -> str:
        """Return deterministic mock output or live Amazon Nova output."""
        if self.use_mock:
            return self._mock_reason(prompt=prompt, system=system)

        if self._runtime is None:
            raise RuntimeError("Bedrock runtime client is not initialized.")

        payload = {
            "modelId": self.model_id,
            "messages": [{"role": "user", "content": [{"text": prompt}]}],
            "inferenceConfig": {"maxTokens": 400, "temperature": 0.3, "topP": 0.9},
        }
        if system:
            payload["system"] = [{"text": system}]

        response = self._runtime.converse(**payload)
        content_blocks = response["output"]["message"]["content"]
        text_parts = [block["text"] for block in content_blocks if "text" in block]

        if not text_parts:
            raise RuntimeError("Amazon Nova returned no text content.")

        return "\n".join(text_parts).strip()

    def _mock_reason(self, prompt: str, system: Optional[str] = None) -> str:
        """Return deterministic mock reasoning response."""
        seed = f"{system or 'default'}::{prompt}".encode("utf-8")
        digest = hashlib.sha256(seed).hexdigest()[:8]

        topic_match = re.search(r"(?:topic|for this topic)\s*:\s*(.+)$", prompt, flags=re.IGNORECASE)
        topic = topic_match.group(1).strip() if topic_match else prompt.strip()
        if len(topic) > 72:
            topic = topic[:72].rstrip() + "..."

        if system == "paper_query_generator":
            cleaned = topic.replace('"', "").strip()
            stop = {"for", "with", "and", "the", "this", "using", "from", "into"}
            terms = [t for t in cleaned.split() if len(t) > 2 and t.lower() not in stop]
            a = " ".join(terms[:4]) or cleaned
            b = " ".join(terms[2:7]) or cleaned
            c = " ".join(terms[4:9]) or cleaned
            return "\n".join(
                [
                    cleaned,
                    a,
                    f'"{a}"',
                    f"({a}) AND ({b})",
                    f"({a}) OR ({b})",
                    f"{a} benchmark comparison",
                    f"{a} related work",
                    f"{a} {c}".strip(),
                ]
            )

        if system == "dataset_query_generator":
            cleaned = topic.replace('"', "").strip()
            stop = {"for", "with", "and", "the", "this", "using", "from", "into"}
            terms = [t for t in cleaned.split() if len(t) > 2 and t.lower() not in stop]
            a = " ".join(terms[:4]) or cleaned
            b = " ".join(terms[2:6]) or cleaned
            return "\n".join(
                [
                    f"{a} dataset",
                    f"{a} benchmark dataset",
                    f"{a} kaggle dataset",
                    f"{a} uci dataset",
                    f"{a} university dataset",
                    f"{a} openml dataset",
                    f"{a} hugging face dataset",
                    f"{a} {b} public dataset".strip(),
                ]
            )

        if system == "paper_reranker":
            ids = re.findall(r"\[(\d+)\]", prompt)
            if not ids:
                return ""
            return ",".join(ids[:20])

        if system == "literature_survey":
            return (
                "Summary: Recent studies cluster around model design and evaluation settings.\n"
                "Themes: benchmark variability | method comparison | domain adaptation\n"
                "Findings: evaluation protocols differ across papers | reproducibility details are often limited | "
                "strong baselines are inconsistently reported\n"
                "OpenQuestions: cross-domain generalization | robustness under data shift | standardized benchmarking"
            )

        if system == "refiner":
            return (
                "Refined section:\n"
                "1. Clarify objective and scope.\n"
                "2. Specify methods and evaluation criteria.\n"
                "3. Tighten contribution statement and limitations."
            )

        checklist = [
            "Define the exact research question and success criteria.",
            "Choose baseline and advanced methods with clear comparison rules.",
            "Specify dataset, metrics, and a reproducible evaluation protocol.",
        ]
        idx = int(digest[:2], 16) % len(checklist)
        ordered = [checklist[idx], checklist[(idx + 1) % 3], checklist[(idx + 2) % 3]]

        return " ".join(ordered)
