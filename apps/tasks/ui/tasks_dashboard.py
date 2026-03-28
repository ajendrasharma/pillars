from __future__ import annotations
import os
import subprocess

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
    QTabWidget, QSplitter, QCheckBox
)
from PySide6.QtCore import Qt, Signal

from apps.tasks.ui.kanban_board import KanbanBoard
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
        self._search_input.setStyleSheet("""
            QLineEdit {
                background: #1a1a2a;
                border: 1px solid #2c2c36;
                border-radius: 8px;
                padding: 10px 14px;
                color: #e0e0e0;
                font-size: 13px;
            }
            QLineEdit:focus { border: 1px solid #00f0ff; }
        """)
        self._search_input.textChanged.connect(self._on_query_changed)
        filter_layout.addWidget(self._search_input, stretch=1)

        self._sort_toggle = QCheckBox("⏳ Sort by Due Date")
        self._sort_toggle.setStyleSheet("""
            QCheckBox { color: #58a6ff; font-weight: 600; font-size: 12px; }
            QCheckBox::indicator { border: 1px solid #2c2c36; width: 14px; height: 14px; background: #1a1a2a; border-radius: 3px; }
            QCheckBox::indicator:checked { background: #00f0ff; }
        """)
        self._sort_toggle.toggled.connect(self._on_query_changed)
        filter_layout.addWidget(self._sort_toggle)
        
        self._diary_btn = QPushButton("📜 View Diary File")
        self._diary_btn.setStyleSheet("""
            QPushButton { 
                background: #1a1a2a; border: 1px solid #2c2c36; border-radius: 8px; 
                padding: 6px 12px; color: #e0e0e0; font-size: 11px;
            }
            QPushButton:hover { background: #2c2c36; }
        """)
        self._diary_btn.clicked.connect(self._on_view_diary)
        filter_layout.addWidget(self._diary_btn)
        
        layout.addLayout(filter_layout)

        # ── Tabbed Views ──
        self._tabs = QTabWidget()
        self._tabs.setStyleSheet("""
            QTabWidget::pane { border: 1px solid #2c2c36; background: transparent; }
            QTabBar::tab {
                background: #11111a;
                color: #888;
                padding: 8px 16px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                min-width: 120px;
                border: 1px solid transparent;
            }
            QTabBar::tab:selected {
                background: transparent;
                color: #00f0ff;
                border: 1px solid #2c2c36;
                border-bottom: 2px solid #00f0ff;
                font-weight: bold;
            }
            QTabBar::tab:hover:!selected { background: #1a1a2a; color: #d0d0d0; }
        """)
        
        # TAB 1: Kanban Board
        self._board_tab = QWidget()
        board_layout = QVBoxLayout(self._board_tab)
        board_layout.setContentsMargins(0, 0, 0, 0)
        
        self._kanban = KanbanBoard(self._tm)
        board_layout.addWidget(self._kanban)
        
        self._tabs.addTab(self._board_tab, "📋 Board View")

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
        self._kanban.task_edit_requested.connect(self._on_edit_task)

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
        self._kanban.refresh(filter_text=query, sort_by_date=sort)
        self._calendar.refresh()

    def refresh(self):
        self._kanban.refresh(
            filter_text=self._search_input.text(),
            sort_by_date=self._sort_toggle.isChecked()
        )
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
