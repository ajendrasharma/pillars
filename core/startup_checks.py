from __future__ import annotations

import os
from datetime import datetime, timezone, date
from typing import List

from apps.tasks.controllers.task_manager import TaskManager


class StartupIssue:
    """A structured issue found during startup checks."""

    def __init__(self, severity: str, category: str, message: str):
        """
        Parameters
        ----------
        severity: "info" | "warning" | "critical"
        category: human-readable category, e.g. "PARA Folders" or "Task Links"
        message:  human-readable description
        """
        self.severity = severity
        self.category = category
        self.message = message

    def __str__(self) -> str:
        return f"[{self.severity.upper()}] {self.category}: {self.message}"


class StartupChecks:
    """Runs a battery of health checks at platform boot time.

    Checks performed
    ----------------
    1. PARA folder existence  – warns if any configured PARA folder is missing.
    2. Task linked-file validity – flags broken file paths attached to tasks.
    3. Overdue task detection – lists tasks with a past due_date and non-Done status.
    """

    def __init__(self, para_paths: dict[str, str] | None = None,
                 task_manager: TaskManager | None = None):
        """
        Parameters
        ----------
        para_paths:
            A mapping of pillar label → absolute path, e.g.
            ``{"Projects": "/…/Projects", "Areas": "/…/Areas"}``.
        task_manager:
            The active :class:`~apps.tasks.models.task_manager.TaskManager`.
            If ``None``, task-related checks are skipped.
        """
        self._para_paths = para_paths or {}
        self._task_manager = task_manager
        self.issues: List[StartupIssue] = []

    def run_all(self) -> List[StartupIssue]:
        """Execute all startup checks and return the list of issues found."""
        self.issues.clear()
        self._check_para_folders()
        self._check_task_file_links()
        self._check_overdue_tasks()
        return self.issues

    # ------------------------------------------------------------------
    # Check 1 – PARA folders
    # ------------------------------------------------------------------

    def _check_para_folders(self) -> None:
        for label, path in self._para_paths.items():
            if not os.path.isdir(path):
                self.issues.append(StartupIssue(
                    severity="warning",
                    category="PARA Folders",
                    message=f"'{label}' folder is missing: {path!r}. "
                            "It will be created automatically on first launch.",
                ))

    # ------------------------------------------------------------------
    # Check 2 – Task linked-file validity (Pydantic model inspection)
    # ------------------------------------------------------------------

    def _check_task_file_links(self) -> None:
        if self._task_manager is None:
            return
        for task in self._task_manager.list_tasks():
            for lf in task.linked_files:
                if not os.path.exists(lf.path):
                    self.issues.append(StartupIssue(
                        severity="warning",
                        category="Task Links",
                        message=(
                            f"Broken file link in task '{task.title}' "
                            f"(id={task.task_id}): {lf.path!r} not found on disk."
                        ),
                    ))

    # ------------------------------------------------------------------
    # Check 3 – Overdue tasks
    # ------------------------------------------------------------------

    def _check_overdue_tasks(self) -> None:
        if self._task_manager is None:
            return
        from datetime import datetime
        now = datetime.now()
        for task in self._task_manager.list_tasks():
            if task.due_date is None or task.status.lower() in ("done",):
                continue
            if task.due_date < now:
                self.issues.append(StartupIssue(
                    severity="warning",
                    category="Overdue Tasks",
                    message=(
                        f"Task '{task.title}' was due on "
                        f"{task.due_date.strftime('%Y-%m-%d')} "
                        f"and is still '{task.status}'."
                    ),
                ))


def run_startup_checks(service_locator) -> List[StartupIssue]:
    """Convenience function called from ``main.py`` after services are registered.

    Builds the check context from registered services and returns all issues.
    """
    config = service_locator.get("config")

    # PARA paths from config or defaults
    config_para_base = config.get("para.base_dir") if config else None
    para_base = config_para_base or os.path.join(os.path.expanduser("~"), "PILLARS_PARA")
    
    para_paths = {
        "Projects":  config.get("para.projects_path", os.path.join(para_base, "Projects")) if config else os.path.join(para_base, "Projects"),
        "Areas":     config.get("para.areas_path", os.path.join(para_base, "Areas")) if config else os.path.join(para_base, "Areas"),
        "Resources": config.get("para.resources_path", os.path.join(para_base, "Resources")) if config else os.path.join(para_base, "Resources"),
        "Archives":  config.get("para.archives_path", os.path.join(para_base, "Archives")) if config else os.path.join(para_base, "Archives"),
        "Inbox":     config.get("para.inbox_path", os.path.join(para_base, "Inbox")) if config else os.path.join(para_base, "Inbox"),
    }

    # Task manager (optional – only if tasks.json exists)
    task_manager = None
    default_tasks_file = os.path.join(os.getcwd(), "apps", "tasks", "data", "tasks.json")
    tasks_file = config.get("tasks.database_path", default_tasks_file) if config else default_tasks_file
    
    if os.path.isfile(tasks_file):
        task_manager = TaskManager(storage_path=tasks_file)

    checker = StartupChecks(para_paths=para_paths, task_manager=task_manager)
    issues = checker.run_all()

    event_bus = service_locator.get("bus")
    for issue in issues:
        print(issue)
        if event_bus:
            event_bus.publish("startup_issue", {
                "severity": issue.severity,
                "category": issue.category,
                "message": issue.message,
            })

    return issues
