from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import List

from pydantic import BaseModel

from apps.tasks.models.task_model import Task, LinkedFile, Project

logger = logging.getLogger("pillars.tasks.task_manager")


class TaskManager:
    """Manages CRUD operations for :class:`Task` objects.

    The tasks are persisted to a JSON file (``tasks.json``) located in the
    application data directory. All interactions use Pydantic's ``model_dump``
    with ``mode='json'`` to ensure proper serialization of complex types such
    as ``datetime`` and ``UUID``.
    """

    def __init__(self, storage_path: str | os.PathLike | None = None):
        # Default storage location to ``apps/tasks/data/tasks.json``
        default_path = Path(__file__).resolve().parents[1] / "data" / "tasks.json"
        self.storage_path = Path(storage_path) if storage_path else default_path
        self.diary_path = self.storage_path.parent / "diary.jsonl"
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._projects: List[Project] = []
        self._load()

    # ---------------------------------------------------------------------
    # Persistence helpers
    # ---------------------------------------------------------------------
    def _load(self) -> None:
        """Load tasks from ``self.storage_path`` if the file exists.
        """
        if self.storage_path.is_file():
            try:
                raw_data = json.loads(self.storage_path.read_text(encoding="utf-8"))
                self._projects = []
                
                if raw_data and isinstance(raw_data, list):
                    if len(raw_data) > 0 and "task_id" in raw_data[0]:
                        # Legacy flat schema migration
                        logger.info("Detected legacy flat-list schema — migrating to project schema.")
                        migrated_project = Project(project_name="Migrated Tasks")
                        migrated_project.tasks = [Task.model_validate(item) for item in raw_data]
                        self._projects.append(migrated_project)
                        self._save()
                    else:
                        self._projects = [Project.model_validate(item) for item in raw_data]

                total = sum(len(p.tasks) for p in self._projects)
                logger.info(
                    "Successfully loaded %d task(s) from %s",
                    total,
                    self.storage_path,
                )

                # Migration: default null due_dates to today so tasks appear in Agenda
                today = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
                migrated_count = 0
                for proj in self._projects:
                    for task in proj.tasks:
                        if task.due_date is None:
                            task.due_date = today
                            migrated_count += 1
                if migrated_count:
                    logger.info(
                        "Migrated %d task(s) with null due_date → today (%s).",
                        migrated_count,
                        today.strftime("%Y-%m-%d"),
                    )
                    self._save()
            except Exception as exc:
                logger.error(
                    "Failed to load tasks from %s: %s",
                    self.storage_path,
                    exc,
                    exc_info=True,
                )
                self._projects = []
        else:
            logger.info(
                "No tasks.json found at %s — starting with empty project.",
                self.storage_path,
            )
            self._projects = [Project(project_name="Default Project")]

    def _save(self) -> None:
        """Serialise the current task list to ``self.storage_path`` using atomic writes.
        Handles conflicts if the file is locked by another process.
        """
        import tempfile
        serialised = [proj.model_dump(mode="json") for proj in self._projects]
        data_str = json.dumps(serialised, indent=2)
        
        fd, temp_path = tempfile.mkstemp(dir=self.storage_path.parent, prefix="tasks_", suffix=".tmp")
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(data_str)
            os.replace(temp_path, self.storage_path)
            logger.debug("tasks.json written atomically to %s", self.storage_path)
            
            # Emit global platform signal (Event Bus)
            from core.service_locator import ServiceLocator
            bus = ServiceLocator().get("bus")
            if bus:
                try:
                    bus.publish("tasks_updated", {})
                except Exception as e:
                    logger.warning("Error emitting 'tasks_updated' on bus: %s", e)
        except OSError as e:
            logger.error("CRITICAL: Failed to save tasks.json — %s", e, exc_info=True)
            from PySide6.QtWidgets import QApplication, QMessageBox
            if QApplication.instance():
                QMessageBox.warning(
                    None, 
                    "Save Conflict Detected", 
                    f"tasks.json is locked or inaccessible. Your latest changes are queued in memory but could not be saved to disk.\n\nError: {e}"
                )
        finally:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass

    def _log_to_diary(self, action: str, task: Task) -> None:
        """Append a record of the action to the diary file and the global ActivityLogger."""
        from datetime import datetime, timezone
        from core.service_locator import ServiceLocator
        
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "task": task.model_dump(mode="json")
        }
        
        # Log to global platform activity.jsonl
        logger = ServiceLocator.get("logger")
        if logger:
            logger.log_action("tasks", f"TASK_{action.upper()}", {
                "id": str(task.task_id),
                "title": task.title,
                "status": task.status
            })

        try:
            with open(self.diary_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception as e:
            print(f"[TaskManager] Warning: Could not write to diary: {e}")

    # ---------------------------------------------------------------------
    # CRUD API
    # ---------------------------------------------------------------------
    def create_task(self, task: Task) -> Task:
        """Add a new task and persist the change.
        If ``task.due_date`` is ``None``, it is defaulted to today at noon.
        """
        if task.due_date is None:
            task.due_date = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
        if not self._projects:
            self._projects.append(Project(project_name="Default Project"))
        self._projects[0].tasks.append(task)
        self._save()
        self._log_to_diary("create", task)
        logger.info("Created task '%s' (id=%s)", task.title, task.task_id)
        return task

    @property
    def all_projects(self) -> List[Project]:
        """Return the list of all projects containing tasks."""
        return self._projects

    def get_task(self, task_id: str | "uuid.UUID") -> Task | None:
        """Retrieve a task by its identifier.
        """
        for proj in self._projects:
            for task in proj.tasks:
                if str(task.task_id) == str(task_id):
                    return task
        return None

    def update_task(self, updated_task: Task) -> bool:
        """Replace an existing task with ``updated_task``.

        Returns ``True`` if the task was found and updated, otherwise ``False``.
        """
        for proj in self._projects:
            for idx, task in enumerate(proj.tasks):
                if str(task.task_id) == str(updated_task.task_id):
                    proj.tasks[idx] = updated_task
                    self._save()
                    self._log_to_diary("update", updated_task)
                    return True
        return False

    def delete_task(self, task_id: str | "uuid.UUID") -> bool:
        """Remove a task from the store and clean up DAG references."""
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
            logger.warning("delete_task: task id %s not found.", task_id_str)
            return False

        # DAG cleanup: remove the deleted ID from every other task's blocked_by
        cleaned_count = 0
        for proj in self._projects:
            for task in proj.tasks:
                if task_id_str in task.blocked_by:
                    task.blocked_by = [b for b in task.blocked_by if b != task_id_str]
                    cleaned_count += 1

        logger.info(
            "Deleted task '%s' (id=%s). Removed from %d blocked_by array(s).",
            task_to_del.title,
            task_id_str,
            cleaned_count,
        )
        self._save()
        self._log_to_diary("delete", task_to_del)
        return True

    def chain_delete_task(self, task_id: str | "uuid.UUID") -> int:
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
        logger.info(
            "chain_delete_task: collected %d task(s) to delete: %s",
            len(deleted_ids),
            deleted_ids,
        )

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
                logger.info("Chain-deleted task '%s' (id=%s).", task_to_del.title, did)
                count += 1

        if count:
            for proj in self._projects:
                for task in proj.tasks:
                    task.blocked_by = [b for b in task.blocked_by if b not in deleted_ids]
            self._save()

        return count

    def list_tasks(self) -> List[Task]:
        """Return a shallow copy of the internal task list.
        """
        all_tasks = []
        for p in self._projects:
            all_tasks.extend(p.tasks)
        return list(all_tasks)

    def is_task_blocked(self, task: Task) -> bool:
        if not task.blocked_by:
            return False
        for blocker_id in task.blocked_by:
            blocker = self.get_task(blocker_id)
            if blocker and blocker.status != "done":
                return True
        return False

    # ---------------------------------------------------------------------
    # Convenience helpers for UI layers
    # ---------------------------------------------------------------------
    def add_linked_file(self, task_id: str | "uuid.UUID", file_path: str) -> bool:
        """Create a :class:`LinkedFile` entry for ``task_id``.
        """
        task = self.get_task(task_id)
        if not task:
            return False
        linked = LinkedFile(path=file_path)
        task.linked_files.append(linked)
        return self.update_task(task)
