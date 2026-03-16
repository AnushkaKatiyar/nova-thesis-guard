"""Utility helpers for loading local JSON data."""

import json
from pathlib import Path


def load_sample_papers(path: Path) -> list[dict]:
    """Load sample papers from JSON. Return empty list on failure."""
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (FileNotFoundError, json.JSONDecodeError):
        return []
