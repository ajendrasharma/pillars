"""
DependencyGraphValidator
========================
A stateless utility service that performs DFS-based cycle detection on a
proposed task graph *before* any changes are committed to disk.

Usage
-----
    from apps.tasks.controllers.dependency_validator import DependencyGraphValidator

    ok, err = DependencyGraphValidator.validate_no_cycle(all_tasks, proposed_task)
    if not ok:
        # Reject the update — do NOT call TaskManager._save()
        show_error(err)
"""
from __future__ import annotations

from typing import List, Tuple

from apps.tasks.models.task_model import Task


class DependencyGraphValidator:
    """Stateless cycle-detection service for the Task DAG."""

    @staticmethod
    def validate_no_cycle(
        all_tasks: List[Task],
        proposed_task: Task,
    ) -> Tuple[bool, str]:
        """Check that adding/modifying ``proposed_task.blocked_by`` does not
        introduce a cycle into the DAG.

        Parameters
        ----------
        all_tasks:
            The *current* complete task list (before the proposed update is applied).
        proposed_task:
            The task object with its *new* ``blocked_by`` values already set.

        Returns
        -------
        (True, "")
            Graph remains acyclic — safe to save.
        (False, error_message)
            Cycle detected — caller must reject the save and surface the error.
        """
        # Build adjacency map from proposed state:
        # edge A → B means "B is blocked by A" (A must complete before B)
        task_map: dict[str, Task] = {}
        for t in all_tasks:
            if str(t.task_id) == str(proposed_task.task_id):
                task_map[str(proposed_task.task_id)] = proposed_task
            else:
                task_map[str(t.task_id)] = t

        # Also ensure the proposed task is in the map even if it's new
        task_map[str(proposed_task.task_id)] = proposed_task

        visited: set[str] = set()
        path: set[str] = set()

        def _dfs(tid: str) -> bool:
            """Return True if a cycle is detected on this path."""
            if tid in path:
                return True
            if tid in visited:
                return False

            visited.add(tid)
            path.add(tid)

            task = task_map.get(tid)
            if task:
                for blocker_id in task.blocked_by:
                    if _dfs(blocker_id):
                        return True

            path.discard(tid)
            return False

        for tid in list(task_map.keys()):
            if _dfs(tid):
                cycle_task = task_map.get(str(proposed_task.task_id))
                label = cycle_task.title if cycle_task else str(proposed_task.task_id)
                return (
                    False,
                    f"Circular dependency detected involving task '{label}'.\n\n"
                    "This change would create a loop in the DAG and has been rejected.\n"
                    "Please revise the dependency chain before saving.",
                )

        return True, ""

    @staticmethod
    def validate_project_graph(tasks: List[Task]) -> Tuple[bool, str]:
        """Validate an entire batch of tasks (e.g. during AI import).

        Returns the same (bool, message) contract as ``validate_no_cycle``.
        """
        task_map = {str(t.task_id): t for t in tasks}
        visited: set[str] = set()
        path: set[str] = set()

        def _dfs(tid: str) -> bool:
            if tid in path:
                return True
            if tid in visited:
                return False
            visited.add(tid)
            path.add(tid)
            task = task_map.get(tid)
            if task:
                for blocker_id in task.blocked_by:
                    if blocker_id in task_map and _dfs(blocker_id):
                        return True
            path.discard(tid)
            return False

        for tid in list(task_map.keys()):
            if _dfs(tid):
                return (
                    False,
                    "Circular dependency detected in the imported project graph. "
                    "Please review the `blocked_by` relationships.",
                )
        return True, ""
