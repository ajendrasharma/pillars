from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

from apps.tasks.models.task_model import Task, LinkedFile, LinkedEntity, Project
from apps.tasks.controllers.dependency_validator import DependencyGraphValidator

logger = logging.getLogger("pillars.tasks.task_manager")


class TaskManager:
    """Single Source of Truth controller for the Tasks data store.

    Responsibilities
    ----------------
    - CRUD operations on :class:`Task` objects organised inside :class:`Project` containers.
    - Atomic JSON persistence (temp-file swap strategy).
    - DAG integrity: delegates cycle detection to :class:`DependencyGraphValidator`
      before every ``blocked_by`` mutation is committed.
    - Diary ledger: appends structured JSONL entries on every state change.
    """

    def __init__(self, storage_path: str | os.PathLike | None = None):
        default_path = Path(__file__).resolve().parents[1] / "data" / "tasks.json"
        self.storage_path = Path(storage_path) if storage_path else default_path
        self.diary_path = self.storage_path.parent / "diary.jsonl"
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._projects: List[Project] = []
        self._load()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _load(self) -> None:
        if self.storage_path.is_file():
            try:
                raw_data = json.loads(self.storage_path.read_text(encoding="utf-8"))
                self._projects = []

                if raw_data and isinstance(raw_data, list):
                    if len(raw_data) > 0 and "task_id" in raw_data[0]:
                        logger.info("Detected legacy flat-list schema — migrating to project schema.")
                        migrated_project = Project(project_name="Migrated Tasks")
                        migrated_project.tasks = [Task.model_validate(item) for item in raw_data]
                        self._projects.append(migrated_project)
                        self._save()
                    else:
                        self._projects = [Project.model_validate(item) for item in raw_data]

                total = sum(len(p.tasks) for p in self._projects)
                logger.info("Loaded %d task(s) from %s", total, self.storage_path)

                # Migration: null due_dates → today at noon
                today = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
                migrated_count = 0
                for proj in self._projects:
                    for task in proj.tasks:
                        if task.due_date is None:
                            task.due_date = today
                            migrated_count += 1
                if migrated_count:
                    logger.info("Assigned due_date=today to %d task(s).", migrated_count)
                    self._save()

            except Exception as exc:
                logger.error("Failed to load tasks from %s: %s", self.storage_path, exc, exc_info=True)
                self._projects = []
        else:
            logger.info("No tasks.json at %s — starting empty.", self.storage_path)
            self._projects = [Project(project_name="Default Project")]

    def _save(self) -> None:
        import tempfile
        serialised = [proj.model_dump(mode="json") for proj in self._projects]
        data_str = json.dumps(serialised, indent=2)

        fd, temp_path = tempfile.mkstemp(dir=self.storage_path.parent, prefix="tasks_", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(data_str)
            os.replace(temp_path, self.storage_path)
            logger.debug("tasks.json written atomically to %s", self.storage_path)

            from core.service_locator import ServiceLocator
            bus = ServiceLocator().get("bus")
            if bus:
                try:
                    bus.publish("tasks_updated", {})
                except Exception as e:
                    logger.warning("Error emitting 'tasks_updated': %s", e)
        except OSError as e:
            logger.error("CRITICAL: Failed to save tasks.json — %s", e, exc_info=True)
            from PySide6.QtWidgets import QApplication, QMessageBox
            if QApplication.instance():
                QMessageBox.warning(
                    None,
                    "Save Conflict",
                    f"tasks.json is locked or inaccessible.\n\nError: {e}",
                )
        finally:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass

    def _log_to_diary(self, action: str, task: Task) -> None:
        from datetime import datetime, timezone
        from core.service_locator import ServiceLocator

        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "task": task.model_dump(mode="json"),
        }

        act_logger = ServiceLocator.get("logger")
        if act_logger:
            act_logger.log_action("tasks", f"TASK_{action.upper()}", {
                "id": str(task.task_id),
                "title": task.title,
                "status": task.status,
            })

        try:
            with open(self.diary_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception as e:
            logger.warning("Could not write to diary: %s", e)

    # ------------------------------------------------------------------
    # Project-level API
    # ------------------------------------------------------------------

    @property
    def all_projects(self) -> List[Project]:
        return self._projects

    def create_project(self, project: Project) -> Project:
        """Add a fully-built and validated :class:`Project` to the store."""
        self._projects.append(project)
        self._save()
        logger.info("Created project '%s' with %d task(s).", project.project_name, len(project.tasks))
        for task in project.tasks:
            self._log_to_diary("create", task)
        return project

    # ------------------------------------------------------------------
    # Task CRUD
    # ------------------------------------------------------------------

    def create_task(self, task: Task, project_index: int = 0) -> Task:
        """Add a single task.  Defaults to today noon if no ``due_date``."""
        if task.due_date is None:
            task.due_date = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
        if not self._projects:
            self._projects.append(Project(project_name="Default Project"))
        self._projects[project_index].tasks.append(task)
        self._save()
        self._log_to_diary("create", task)
        logger.info("Created task '%s' (id=%s)", task.title, task.task_id)
        return task

    def get_task(self, task_id: str) -> Task | None:
        for proj in self._projects:
            for task in proj.tasks:
                if str(task.task_id) == str(task_id):
                    return task
        return None

    def update_task(self, updated_task: Task) -> Tuple[bool, str]:
        """Replace an existing task, running DAG validation if ``blocked_by`` changed.

        Returns
        -------
        (True, "")
            Task saved successfully.
        (False, error_message)
            Cycle detected — the caller must surface the error to the user.
        """
        existing = self.get_task(updated_task.task_id)
        if existing and set(existing.blocked_by) != set(updated_task.blocked_by):
            all_tasks = self.list_tasks()
            ok, err = DependencyGraphValidator.validate_no_cycle(all_tasks, updated_task)
            if not ok:
                logger.warning("update_task: cycle detected — rejecting update for '%s'.", updated_task.title)
                return False, err

        for proj in self._projects:
            for idx, task in enumerate(proj.tasks):
                if str(task.task_id) == str(updated_task.task_id):
                    proj.tasks[idx] = updated_task
                    self._save()
                    self._log_to_diary("update", updated_task)
                    return True, ""
        return False, f"Task '{updated_task.task_id}' not found."

    def delete_task(self, task_id: str) -> bool:
        task_id_str = str(task_id)
        task_to_del = None
        for proj in self._projects:
            for idx, task in enumerate(proj.tasks):
                if str(task.task_id) == task_id_str:
                    task_to_del = proj.tasks.pop(idx)
                    break
            if task_to_del:
                break

        if task_to_del is None:
            logger.warning("delete_task: id %s not found.", task_id_str)
            return False

        # DAG cleanup
        cleaned = 0
        for proj in self._projects:
            for task in proj.tasks:
                if task_id_str in task.blocked_by:
                    task.blocked_by = [b for b in task.blocked_by if b != task_id_str]
                    cleaned += 1

        logger.info("Deleted task '%s' (id=%s). Unblocked %d task(s).", task_to_del.title, task_id_str, cleaned)
        self._save()
        self._log_to_diary("delete", task_to_del)
        return True

    def chain_delete_task(self, task_id: str) -> int:
        """Recursively delete a task and any tasks exclusively blocked by it."""
        task_id_str = str(task_id)
        deleted_ids: set[str] = set()

        def _collect(tid: str):
            if tid in deleted_ids:
                return
            deleted_ids.add(tid)
            for proj in self._projects:
                for task in proj.tasks:
                    if str(task.task_id) in deleted_ids:
                        continue
                    remaining_blockers = [b for b in task.blocked_by if b not in deleted_ids]
                    if not remaining_blockers and tid in task.blocked_by:
                        _collect(str(task.task_id))

        _collect(task_id_str)

        count = 0
        for did in deleted_ids:
            task_to_del = None
            for proj in self._projects:
                for idx, task in enumerate(proj.tasks):
                    if str(task.task_id) == did:
                        task_to_del = proj.tasks.pop(idx)
                        break
                if task_to_del:
                    break
            if task_to_del:
                self._log_to_diary("delete", task_to_del)
                count += 1

        if count:
            for proj in self._projects:
                for task in proj.tasks:
                    task.blocked_by = [b for b in task.blocked_by if b not in deleted_ids]
            self._save()

        logger.info("Chain-deleted %d task(s) starting from id=%s.", count, task_id_str)
        return count

    def list_tasks(self) -> List[Task]:
        """Flat list of all tasks across all projects."""
        result = []
        for p in self._projects:
            result.extend(p.tasks)
        return result

    def get_actionable_tasks(self) -> List[Task]:
        """Return tasks that are not done/archived AND have no incomplete blockers."""
        return [
            t for t in self.list_tasks()
            if t.status not in ("done", "archived") and not self.is_task_blocked(t)
        ]

    def is_task_blocked(self, task: Task) -> bool:
        """True if the task has at least one incomplete predecessor."""
        if not task.blocked_by:
            return False
        for blocker_id in task.blocked_by:
            blocker = self.get_task(blocker_id)
            if blocker and blocker.status != "done":
                return True
        return False

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------

    def add_linked_file(self, task_id: str, file_path: str) -> bool:
        task = self.get_task(task_id)
        if not task:
            return False
        task.linked_files.append(LinkedFile(path=file_path))
        result, _ = self.update_task(task)
        return result

    def add_linked_entity(self, task_id: str, uri: str, label: str = "") -> bool:
        """Attach a ``LinkedEntity`` (para://, yt://, file://) to a task."""
        task = self.get_task(task_id)
        if not task:
            return False
        task.linked_entities.append(LinkedEntity(uri=uri, label=label))
        result, _ = self.update_task(task)
        return result
