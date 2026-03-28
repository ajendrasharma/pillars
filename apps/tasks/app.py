from __future__ import annotations

import os

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QLabel,
    QPushButton, QInputDialog, QSizePolicy, QSplitter,
)
from PySide6.QtCore import Qt

from core.base_app import BaseApp
from apps.tasks.controllers.task_manager import TaskManager
from apps.tasks.controllers.file_linker import FileLinker
from apps.tasks.ui.tasks_dashboard import TasksDashboard


class TasksApp(BaseApp):
    """Phase 3 – Full Tasks & Calendar implementation of :class:`BaseApp`."""

    def __init__(self):
        super().__init__()
        self._main_view: QWidget | None = None
        self.service_locator = None
        self._task_manager: TaskManager | None = None
        self._file_linker: FileLinker | None = None

    @property
    def app_id(self) -> str:
        return "task_planner"

    @property
    def app_name(self) -> str:
        return "Task Planner"

    @property
    def app_icon_path(self) -> str:
        return os.path.join(os.getcwd(), "assets", "tasks_icon.png")

    def initialize(self, service_locator) -> None:
        self.service_locator = service_locator
        event_bus = service_locator.get("bus")
        # Subscribe to configuration updates
        if event_bus:
            event_bus.subscribe("config_updated", self._on_config_updated)

        from core.config_manager import ConfigManager
        config = service_locator.get("config")
        # Ensure we have a ConfigManager type for downstream dot-notation if needed, 
        # though service_locator.get returns whatever was registered.

        
        # Shared storage in apps/tasks/data/tasks.json
        default_path = os.path.join(os.getcwd(), "apps", "tasks", "data", "tasks.json")
        storage_path = config.get("tasks.database_path", default_path) if config else default_path
        
        from PySide6.QtWidgets import QApplication
        if not os.path.isfile(storage_path) and QApplication.instance():
            from PySide6.QtWidgets import QMessageBox, QFileDialog
            msg = QMessageBox()
            msg.setIcon(QMessageBox.Warning)
            msg.setWindowTitle("Backend Missing")
            msg.setText(f"The backend notes/database at:\n\n{storage_path}\n\n...is missing or moved.")
            msg.setInformativeText("Would you like to locate and link the diary/database file again?")
            msg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            
            if msg.exec() == QMessageBox.Yes:
                new_path, _ = QFileDialog.getOpenFileName(None, "Link Backend Database", os.path.dirname(storage_path), "JSON Files (*.json)")
                if new_path:
                    storage_path = new_path
                    if config:
                        config.set("tasks.database_path", storage_path)
                        config.save()
                        
        os.makedirs(os.path.dirname(storage_path), exist_ok=True)

        self._task_manager = TaskManager(storage_path=storage_path)
        self._file_linker = FileLinker(self._task_manager, event_bus)

    def get_main_view(self) -> QWidget:
        if self._main_view is None:
            self._main_view = self._build_view()
        return self._main_view

    def cleanup(self) -> None:
        if self._file_linker:
            self._file_linker.teardown()

    def get_app_toolbar(self) -> QWidget | None:
        """Provide 'New Task' button to the unified shell header."""
        tb = QWidget()
        layout = QHBoxLayout(tb)
        layout.setContentsMargins(0, 0, 0, 0)

        add_btn = QPushButton("＋  New Task")
        add_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #00f0ff, stop:1 #7000ff);
                border: none;
                border-radius: 6px;
                color: #000;
                font-weight: 700;
                font-size: 12px;
                padding: 6px 16px;
            }
            QPushButton:hover { opacity: 0.9; }
        """)
        add_btn.clicked.connect(self._on_add_task)
        layout.addWidget(add_btn)
        return tb

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _build_view(self) -> QWidget:
        container = QWidget()
        root = QVBoxLayout(container)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._dashboard = TasksDashboard(self._task_manager)
        root.addWidget(self._dashboard, stretch=1)

        return container

    def _edit_task(self, task_id: str):
        task = self._task_manager.get_task(task_id)
        if task:
            from apps.tasks.ui.task_detail_dialog import TaskDetailDialog
            bus = self.service_locator.get("bus")
            dialog = TaskDetailDialog(self._task_manager, bus, task=task, parent=self._main_view)
            if dialog.exec():
                self._dashboard.refresh()

    def _on_add_task(self) -> None:
        # Check if dashboard exists (it should after get_main_view is called by shell)
        if not self._dashboard:
            return
            
        from apps.tasks.ui.task_detail_dialog import TaskDetailDialog
        bus = self.service_locator.get("bus")
        dialog = TaskDetailDialog(self._task_manager, bus, parent=self._dashboard)
        if dialog.exec():
            self._dashboard.refresh()

    def _on_config_updated(self, settings: dict):
        """Update tasks database if specified in global preferences."""
        new_db_path = settings.get("tasks.database_path")
        if new_db_path and new_db_path != self._task_manager.storage_path:
            # Re-initialize Task Manager with new backend
            self._task_manager = TaskManager(storage_path=new_db_path)
            # Link to UI
            if self._dashboard:
                self._dashboard._tm = self._task_manager
                self._dashboard.refresh()
            if self._file_linker:
                self._file_linker._task_manager = self._task_manager
