from __future__ import annotations
import os
import subprocess

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
    QTabWidget, QSplitter, QCheckBox
)
from PySide6.QtCore import Qt, Signal

from apps.tasks.ui.kanban_board import KanbanBoard
from apps.tasks.ui.agenda_view import AgendaView
from apps.tasks.ui.calendar_view import CalendarView
from apps.tasks.ui.diary_view import DiaryView
from apps.tasks.controllers.task_manager import TaskManager

class TasksDashboard(QWidget):
    """Main dashboard combining Kanban, Calendar, and Search/Filter."""

    def __init__(self, task_manager: TaskManager, parent=None):
        super().__init__(parent)
        self.setObjectName("TasksDashboard")
        self._tm = task_manager

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # ── Filter Bar ──
        filter_layout = QHBoxLayout()
        filter_layout.setSpacing(10)

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("🔍 Filter tasks by title, @context, or #topic…")
        self._search_input.textChanged.connect(self._on_query_changed)
        filter_layout.addWidget(self._search_input, stretch=1)

        self._sort_toggle = QCheckBox("⏳ Sort by Due Date")
        self._sort_toggle.toggled.connect(self._on_query_changed)
        filter_layout.addWidget(self._sort_toggle)
        
        self._diary_btn = QPushButton("📜 View Diary File")
        self._diary_btn.clicked.connect(self._on_view_diary)
        filter_layout.addWidget(self._diary_btn)
        
        layout.addLayout(filter_layout)

        # ── Tabbed Views ──
        self._tabs = QTabWidget()
        
        # TAB 1: Agenda View
        self._agenda_tab = QWidget()
        agenda_layout = QVBoxLayout(self._agenda_tab)
        agenda_layout.setContentsMargins(0, 0, 0, 0)
        self._agenda = AgendaView(self._tm)
        agenda_layout.addWidget(self._agenda)
        self._tabs.addTab(self._agenda_tab, "⏳ Agenda")
        
        # TAB 2: Kanban Board
        self._board_tab = QWidget()
        board_layout = QVBoxLayout(self._board_tab)
        board_layout.setContentsMargins(0, 0, 0, 0)
        
        self._kanban = KanbanBoard(self._tm)
        board_layout.addWidget(self._kanban)
        
        self._tabs.addTab(self._board_tab, "📋 Board")

        # TAB 3: Graph/Dependency View
        self._dep_tab = QWidget()
        dep_layout = QVBoxLayout(self._dep_tab)
        dep_layout.setContentsMargins(0, 0, 0, 0)
        
        from apps.tasks.ui.dependency_view import DependencyView
        self._dependency_view = DependencyView(self._tm)
        dep_layout.addWidget(self._dependency_view)
        
        self._tabs.addTab(self._dep_tab, "🕸️ Graph")

        # TAB 2: Calendar & Diary View
        self._calendar_tab = QWidget()
        cal_layout = QHBoxLayout(self._calendar_tab)
        cal_layout.setContentsMargins(0, 0, 0, 0)
        
        self._cal_splitter = QSplitter(Qt.Horizontal)
        
        self._calendar = CalendarView(self._tm)
        self._diary = DiaryView(self._tm)
        
        self._cal_splitter.addWidget(self._calendar)
        self._cal_splitter.addWidget(self._diary)
        self._cal_splitter.setSizes([700, 300])
        
        cal_layout.addWidget(self._cal_splitter)
        
        self._tabs.addTab(self._calendar_tab, "📅 Calendar & Diary")
        
        # Connect signals
        self._calendar.date_selected.connect(self._diary.on_date_selected)
        self._calendar.task_selected.connect(self._diary.on_task_selected)
        self._agenda.task_edit_requested.connect(self._on_edit_task)
        self._kanban.task_edit_requested.connect(self._on_edit_task)
        self._dependency_view.task_edit_requested.connect(self._on_edit_task)
        
        from core.service_locator import ServiceLocator
        bus = ServiceLocator().get("bus")
        if bus:
            bus.subscribe("tasks_updated", lambda evt: self.refresh())

        layout.addWidget(self._tabs, stretch=1)

    def _on_edit_task(self, task_id: str, initial_status: str = None):
        task = self._tm.get_task(task_id) if task_id else None
        
        from apps.tasks.ui.task_detail_dialog import TaskDetailDialog
        from core.service_locator import ServiceLocator
        bus = ServiceLocator().get("bus")
        
        dialog = TaskDetailDialog(self._tm, bus, task=task, prefill_status=initial_status, parent=self.window())
        if dialog.exec():
            self.refresh()
            if bus:
                bus.publish("status_message", {"message": "Task saved successfully", "timeout": 3000})

    def _on_query_changed(self):
        query = self._search_input.text()
        sort = self._sort_toggle.isChecked()
        self._agenda.refresh(filter_text=query, sort_by_date=sort)
        self._kanban.refresh(filter_text=query, sort_by_date=sort)
        self._dependency_view.refresh(filter_text=query, sort_by_date=sort)
        self._calendar.refresh()

    def refresh(self):
        query = self._search_input.text()
        sort = self._sort_toggle.isChecked()
        self._agenda.refresh(filter_text=query, sort_by_date=sort)
        self._kanban.refresh(filter_text=query, sort_by_date=sort)
        self._dependency_view.refresh(filter_text=query, sort_by_date=sort)
        self._calendar.refresh()

    def _on_view_diary(self):
        path = self._tm.diary_path
        if not path.exists():
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.information(self, "Diary", "No diary entries yet.")
            return
            
        if os.name == 'nt':
            os.startfile(str(path))
        else:
            subprocess.run(["open", str(path)])
