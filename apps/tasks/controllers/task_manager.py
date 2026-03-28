from __future__ import annotations

import json
import os
from pathlib import Path
from typing import List

from pydantic import BaseModel

from apps.tasks.models.task_model import Task, LinkedFile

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
        self._tasks: List[Task] = []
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
                # ``raw_data`` is expected to be a list of dicts.
                self._tasks = [Task.model_validate(item) for item in raw_data]
            except Exception as exc:
                # Corrupted file – start with an empty list but surface the
                # problem for debugging.
                print(f"[TaskManager] Failed to load tasks: {exc!s}")
                self._tasks = []
        else:
            self._tasks = []

    def _save(self) -> None:
        """Serialise the current task list to ``self.storage_path`` using atomic writes.
        Handles conflicts if the file is locked by another process.
        """
        import tempfile
        serialised = [task.model_dump(mode="json") for task in self._tasks]
        data_str = json.dumps(serialised, indent=2)
        
        fd, temp_path = tempfile.mkstemp(dir=self.storage_path.parent, prefix="tasks_", suffix=".tmp")
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(data_str)
            os.replace(temp_path, self.storage_path)
        except OSError as e:
            from PySide6.QtWidgets import QApplication, QMessageBox
            print(f"[TaskManager] CRITICAL: Failed to save tasks.json! Error: {e}")
            if QApplication.instance():
                # Avoid crashing, safe UI warning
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
        """
        self._tasks.append(task)
        self._save()
        self._log_to_diary("create", task)
        return task

    def get_task(self, task_id: str | "uuid.UUID") -> Task | None:
        """Retrieve a task by its identifier.
        """
        for task in self._tasks:
            if str(task.task_id) == str(task_id):
                return task
        return None

    def update_task(self, updated_task: Task) -> bool:
        """Replace an existing task with ``updated_task``.

        Returns ``True`` if the task was found and updated, otherwise ``False``.
        """
        for idx, task in enumerate(self._tasks):
            if str(task.task_id) == str(updated_task.task_id):
                self._tasks[idx] = updated_task
                self._save()
                self._log_to_diary("update", updated_task)
                return True
        return False

    def delete_task(self, task_id: str | "uuid.UUID") -> bool:
        """Remove a task from the store.
        """
        for idx, task in enumerate(self._tasks):
            if str(task.task_id) == str(task_id):
                task_to_del = self._tasks.pop(idx)
                self._save()
                self._log_to_diary("delete", task_to_del)
                return True
        return False

    def list_tasks(self) -> List[Task]:
        """Return a shallow copy of the internal task list.
        """
        return list(self._tasks)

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
