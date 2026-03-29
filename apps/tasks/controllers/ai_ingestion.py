"""
AIIngestionService
==================
Parses raw JSON payloads from external LLMs into validated ``Project`` /
``Task`` Pydantic model instances, handling UUID remapping and DAG validation.

Expected Input Format
---------------------
The service accepts three flexible input shapes:

1. A *single Project object*::

    {
      "project_name": "My Project",
      "tasks": [
        {"id": "t1", "title": "Research", "blocked_by": []},
        {"id": "t2", "title": "Write", "blocked_by": ["t1"]}
      ]
    }

2. A *list of Project objects* (multi-project import).

3. A *bare task list* (wrapped automatically into a default project)::

    [{"id": "t1", "title": "Task", "blocked_by": []}]

Required task fields: ``id``, ``title``, ``blocked_by``.
Optional task fields: ``description``, ``status``, ``priority``,
``estimated_minutes``, ``tags``.
"""
from __future__ import annotations

import json
import logging
import uuid
from typing import List, Tuple

from apps.tasks.models.task_model import Project, Task
from apps.tasks.controllers.dependency_validator import DependencyGraphValidator

logger = logging.getLogger("pillars.tasks.ai_ingestion")

# Fields that are directly mappable from the AI payload onto the Task model
_PASSTHROUGH_FIELDS = {
    "title", "description", "status", "priority",
    "estimated_minutes", "tags",
}
_VALID_STATUSES = {"in_line", "active", "on_hold", "done", "archived"}


class AIIngestionService:
    """Validates, sanitises, and imports AI-generated project JSON into the
    TaskManager without polluting the existing task store with malformed data."""

    @staticmethod
    def ingest(raw_json: str) -> Tuple[List[Project], str]:
        """Parse ``raw_json`` and return a validated list of :class:`Project`
        objects ready to be passed to ``TaskManager.create_project()``.

        Returns
        -------
        (projects, "")
            Success — ``projects`` is a non-empty list of validated Project objects.
        ([], error_message)
            Failure — the caller should surface ``error_message`` to the user.
        """
        # ── Step 1: JSON parse ─────────────────────────────────────────────
        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            return [], f"Invalid JSON: {exc}"

        # ── Step 2: Normalise to list of project dicts ─────────────────────
        if isinstance(data, dict) and "tasks" in data:
            proj_list = [data]
        elif isinstance(data, list) and data and isinstance(data[0], dict) and "tasks" in data[0]:
            proj_list = data
        elif isinstance(data, list):
            # Bare task list
            proj_list = [{"project_name": "AI Import", "tasks": data}]
        else:
            return [], (
                "Unsupported JSON shape. Expected a Project object "
                "{\"project_name\": ..., \"tasks\": [...]}, an array of Project "
                "objects, or a bare task array."
            )

        results: List[Project] = []

        for p_idx, p_dict in enumerate(proj_list):
            p_name = p_dict.get("project_name") or f"AI Import #{p_idx + 1}"
            raw_tasks: list = p_dict.get("tasks", [])

            if not isinstance(raw_tasks, list) or not raw_tasks:
                return [], f"Project '{p_name}' contains no tasks."

            # ── Step 3: Structural validation ──────────────────────────────
            temp_ids: set[str] = set()
            for i, t_dict in enumerate(raw_tasks):
                if not isinstance(t_dict, dict):
                    return [], f"Task at index {i} is not an object."
                for required in ("id", "title", "blocked_by"):
                    if required not in t_dict:
                        return [], (
                            f"Schema violation: task at index {i} is missing required "
                            f"field '{required}'."
                        )
                if not isinstance(t_dict["blocked_by"], list):
                    return [], f"'blocked_by' for task '{t_dict['id']}' must be an array."
                temp_ids.add(str(t_dict["id"]))

            # ── Step 4: Orphaned reference check ───────────────────────────
            for t_dict in raw_tasks:
                for ref_id in t_dict["blocked_by"]:
                    if str(ref_id) not in temp_ids:
                        return [], (
                            f"Orphaned reference: task '{t_dict['id']}' has "
                            f"'blocked_by' referencing unknown id '{ref_id}'."
                        )

            # ── Step 5: UUID remapping ─────────────────────────────────────
            id_map: dict[str, str] = {
                str(old_id): str(uuid.uuid4()) for old_id in temp_ids
            }
            task_objects: List[Task] = []
            for t_dict in raw_tasks:
                new_id = id_map[str(t_dict["id"])]
                new_blocked_by = [id_map[str(b)] for b in t_dict["blocked_by"]]

                # Build clean kwargs — only pass known-safe fields
                kwargs: dict = {
                    "task_id": new_id,
                    "blocked_by": new_blocked_by,
                }
                for field in _PASSTHROUGH_FIELDS:
                    if field in t_dict:
                        val = t_dict[field]
                        # Sanitise status
                        if field == "status" and val not in _VALID_STATUSES:
                            val = "in_line"
                        kwargs[field] = val

                if "title" not in kwargs:
                    kwargs["title"] = t_dict.get("title", "Untitled Task")

                try:
                    task_objects.append(Task(**kwargs))
                except Exception as exc:
                    return [], f"Failed to construct task '{t_dict.get('id')}': {exc}"

            # ── Step 6: DAG cycle validation ───────────────────────────────
            ok, err = DependencyGraphValidator.validate_project_graph(task_objects)
            if not ok:
                return [], err

            # ── Step 7: Build Project ──────────────────────────────────────
            project = Project(
                project_name=p_name,
                tasks=task_objects,
            )
            results.append(project)
            logger.info(
                "AIIngestionService: validated project '%s' with %d task(s).",
                p_name,
                len(task_objects),
            )

        return results, ""
