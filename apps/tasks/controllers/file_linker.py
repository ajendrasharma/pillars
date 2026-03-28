from __future__ import annotations

import os

from apps.tasks.controllers.task_manager import TaskManager


class FileLinker:
    """Controller that attaches file paths to Tasks as :class:`LinkedFile` records.

    It also subscribes to the ``para_file_moved`` event published by the PARA
    app's :class:`FileOperationsService`.  When a file moves, any
    :class:`LinkedFile` entries pointing to the old path are auto-updated to
    the new path, preventing broken links.
    """

    def __init__(self, task_manager: TaskManager, event_bus=None):
        """
        Parameters
        ----------
        task_manager:
            The active :class:`TaskManager` instance.
        event_bus:
            The platform :class:`EventBus`.  If provided, the FileLinker
            automatically subscribes to ``para_file_moved``.
        """
        self._tm = task_manager
        self._event_bus = event_bus
        if event_bus is not None:
            event_bus.subscribe("para_file_moved", self._on_file_moved)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def link_file(self, task_id: str, file_path: str) -> bool:
        """Attach *file_path* to the task identified by *task_id*.

        Returns
        -------
        bool
            ``True`` if the link was successfully created and persisted.
        """
        from pathlib import Path
        resolved_path = str(Path(file_path).resolve())
        
        if not os.path.exists(resolved_path):
            print(f"[FileLinker] Warning: file does not exist: {resolved_path!r}")

        from core.service_locator import ServiceLocator
        from core.config_manager import ConfigManager
        config = ServiceLocator.get("config")
        
        if config is None:
            # Fallback for isolated tests or if something is wrong with registry
            from core.config_manager import ConfigManager
            config_path = os.path.join(os.getcwd(), "config", "settings.json")
            config = ConfigManager(config_path)
            config.load()
        
        # Build list of allowed root paths
        para_paths = []
        # Include the main base dir as primary allowed root
        base_dir = config.get("para.base_dir")
        if base_dir:
            para_paths.append(os.path.normcase(os.path.normpath(base_dir)))
        
        # Include specific pillar paths just in case they are outside base_dir (rare but possible)
        for key in ["para.inbox_path", "para.projects_path", "para.areas_path", "para.resources_path", "para.archives_path"]:
            val = config.get(key)
            if val:
                para_paths.append(os.path.normcase(os.path.normpath(val)))
        
        # Normalize target path
        target = os.path.normcase(os.path.normpath(resolved_path))
        
        # Check if target is inside ANY allowed PARA root
        is_allowed = any(target.startswith(p) for p in para_paths if p)
        
        if not is_allowed:
            msg = f"Security Violation: Selected file is outside your PARA workspace ({base_dir or 'Undefined'})."
            if self._event_bus:
                self._event_bus.publish("show_toast", {
                    "title": "Link Disallowed",
                    "message": "File is outside PARA tree. Bounded filesystem enforced.",
                    "type": "error"
                })
            else:
                from PySide6.QtWidgets import QApplication, QMessageBox
                if QApplication.instance():
                    QMessageBox.warning(None, "Security Violation", msg)
            return False

        # DUPLICATE CHECK
        task = self._tm.get_task(task_id)
        if task:
            for lf in task.linked_files:
                if os.path.normcase(os.path.normpath(lf.path)) == os.path.normcase(os.path.normpath(resolved_path)):
                    print(f"[FileLinker] Info: File already linked: {resolved_path}")
                    return False # UI will show "Ensure it is not already linked"

        return self._tm.add_linked_file(task_id, resolved_path)

    def unlink_file(self, task_id: str, file_path: str) -> bool:
        """Remove the :class:`LinkedFile` entry matching *file_path* from *task_id*."""
        task = self._tm.get_task(task_id)
        if not task:
            return False
        original_len = len(task.linked_files)
        task.linked_files = [lf for lf in task.linked_files if lf.path != file_path]
        if len(task.linked_files) == original_len:
            return False
        return self._tm.update_task(task)

    # ------------------------------------------------------------------
    # Event-bus handler
    # ------------------------------------------------------------------

    def _on_file_moved(self, payload: dict) -> None:
        """Auto-heal broken links when the PARA app moves a file.

        The PARA ``FileOperationsService`` publishes::

            event_bus.publish("para_file_moved", {"src": old_path, "dst": new_path})

        This handler iterates all tasks and repairs any :class:`LinkedFile`
        whose ``path`` matches ``src``.
        """
        if not isinstance(payload, dict):
            return
        old_path = payload.get("src", "")
        new_path = payload.get("dst", "")
        if not old_path or not new_path:
            return

        healed = 0
        for task in self._tm.list_tasks():
            changed = False
            for lf in task.linked_files:
                if os.path.normpath(lf.path) == os.path.normpath(old_path):
                    lf.path = new_path
                    changed = True
                    healed += 1
            if changed:
                try:
                    self._tm.update_task(task)
                except Exception as e:
                    import logging
                    logging.basicConfig(filename='tasks.log', level=logging.ERROR)
                    logging.error(f"Auto-heal conflict on '{old_path}': {e}")
                    if self._event_bus:
                        self._event_bus.publish("show_toast", {
                            "title": "Auto-Heal Warning",
                            "message": f"Conflict updating moved file {new_path}. Check tasks.log for details.",
                            "type": "warning"
                        })

        if healed:
            print(f"[FileLinker] Auto-healed {healed} broken link(s): {old_path!r} → {new_path!r}")

    def teardown(self) -> None:
        """Unsubscribe from the event bus (call during app cleanup)."""
        if self._event_bus is not None:
            self._event_bus.unsubscribe(self._on_file_moved)
