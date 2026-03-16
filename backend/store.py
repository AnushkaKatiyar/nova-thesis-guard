"""Simple JSON-backed storage for projects, runs, and comments."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "projects" / "db.json"


def _now_iso() -> str:
    """Return current UTC timestamp in ISO format."""
    return datetime.now(timezone.utc).isoformat()


def _default_db() -> Dict[str, Any]:
    """Build empty DB structure."""
    return {"projects": {}}


def _load_db() -> Dict[str, Any]:
    """Load DB from disk or initialize."""
    if not DB_PATH.exists():
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        data = _default_db()
        DB_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return data

    try:
        return json.loads(DB_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        data = _default_db()
        DB_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return data


def _save_db(data: Dict[str, Any]) -> None:
    """Persist DB to disk."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    DB_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def ensure_project(project_id: Optional[str], title: str = "Untitled Project") -> str:
    """Create project if missing and return project id."""
    db = _load_db()
    pid = project_id or f"proj_{uuid4().hex[:10]}"
    projects = db.setdefault("projects", {})

    if pid not in projects:
        projects[pid] = {
            "id": pid,
            "title": title,
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
            "runs": [],
            "comments": [],
            "pinned_sources": [],
        }
        _save_db(db)

    return pid


def save_run(project_id: str, run_name: str, payload: Dict[str, Any], result: Dict[str, Any]) -> Dict[str, Any]:
    """Save a run version under project."""
    db = _load_db()
    projects = db.setdefault("projects", {})

    if project_id not in projects:
        raise KeyError(f"Project not found: {project_id}")

    run = {
        "id": f"run_{uuid4().hex[:10]}",
        "name": run_name or "Run",
        "created_at": _now_iso(),
        "payload": payload,
        "result": result,
    }
    projects[project_id].setdefault("runs", []).append(run)
    projects[project_id]["updated_at"] = _now_iso()
    _save_db(db)
    return run


def list_projects() -> List[Dict[str, Any]]:
    """List all projects with summary metadata."""
    db = _load_db()
    projects = []
    for project in db.get("projects", {}).values():
        projects.append(
            {
                "id": project.get("id"),
                "title": project.get("title"),
                "created_at": project.get("created_at"),
                "updated_at": project.get("updated_at"),
                "run_count": len(project.get("runs", [])),
                "comment_count": len(project.get("comments", [])),
            }
        )
    projects.sort(key=lambda x: x.get("updated_at") or "", reverse=True)
    return projects


def get_project(project_id: str) -> Dict[str, Any]:
    """Fetch full project details."""
    db = _load_db()
    project = db.get("projects", {}).get(project_id)
    if not project:
        raise KeyError(f"Project not found: {project_id}")
    return project


def add_comment(project_id: str, run_id: Optional[str], section: str, text: str, author: str = "user") -> Dict[str, Any]:
    """Add collaboration comment."""
    db = _load_db()
    project = db.get("projects", {}).get(project_id)
    if not project:
        raise KeyError(f"Project not found: {project_id}")

    comment = {
        "id": f"c_{uuid4().hex[:8]}",
        "run_id": run_id,
        "section": section,
        "text": text,
        "author": author,
        "created_at": _now_iso(),
    }
    project.setdefault("comments", []).append(comment)
    project["updated_at"] = _now_iso()
    _save_db(db)
    return comment


def update_pinned_sources(project_id: str, pinned_sources: List[str]) -> Dict[str, Any]:
    """Replace pinned source identifiers for project."""
    db = _load_db()
    project = db.get("projects", {}).get(project_id)
    if not project:
        raise KeyError(f"Project not found: {project_id}")

    project["pinned_sources"] = pinned_sources
    project["updated_at"] = _now_iso()
    _save_db(db)
    return {"project_id": project_id, "pinned_sources": pinned_sources}
