"""
TasksDashboard
==============
The main Tasks application container.

Revamp: 5-tab layout —
  1. Intake    — Manual task form + AI project import
  2. Graph     — DAG dependency visualizer
  3. Board     — Kanban pipeline (with Blocked pseudo-lane)
  4. Agenda    — Chronological actionable task view + capacity banner
  5. Diary     — Read-only audit ledger (diary.jsonl)
"""
from __future__ import annotations

import json
import os
import subprocess

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
    QTabWidget, QCheckBox, QSplitter, QLabel, QFrame,
    QPlainTextEdit, QMessageBox, QScrollArea
)
from PySide6.QtCore import Qt, Signal

from apps.tasks.ui.kanban_board import KanbanBoard
from apps.tasks.ui.agenda_view import AgendaView
from apps.tasks.ui.dependency_view import DependencyView
from apps.tasks.ui.diary_audit_view import DiaryAuditView
from apps.tasks.controllers.task_manager import TaskManager
from apps.tasks.controllers.ai_ingestion import AIIngestionService


class TasksDashboard(QWidget):
    """Main Tasks app dashboard with 5-tab layout."""

    def __init__(self, task_manager: TaskManager, parent=None):
        super().__init__(parent)
        self.setObjectName("TasksDashboard")
        self._tm = task_manager

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Global Filter Bar ─────────────────────────────────────────────
        filter_bar = QFrame()
        filter_bar.setObjectName("FilterBar")
        filter_bar.setStyleSheet(
            "QFrame#FilterBar { background: #111118; border-bottom: 1px solid #2C2C36; }"
        )
        filter_bar.setFixedHeight(52)
        fb_layout = QHBoxLayout(filter_bar)
        fb_layout.setContentsMargins(16, 0, 16, 0)
        fb_layout.setSpacing(12)

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("🔍  Filter by title, @context, or #topic…")
        self._search_input.textChanged.connect(self._on_query_changed)
        self._search_input.setStyleSheet(
            "QLineEdit { background: #1A1A2A; border: 1px solid #2C2C36; border-radius: 8px; "
            "padding: 6px 12px; color: #E0E0E0; font-size: 12px; }"
            "QLineEdit:focus { border-color: #00E5FF; }"
        )
        fb_layout.addWidget(self._search_input, stretch=1)

        self._sort_toggle = QCheckBox("⏳ Sort by Due Date")
        self._sort_toggle.setStyleSheet("color: #9CA3AF; font-size: 11px;")
        self._sort_toggle.toggled.connect(self._on_query_changed)
        fb_layout.addWidget(self._sort_toggle)

        diary_btn = QPushButton("📖  Diary File")
        diary_btn.setStyleSheet(
            "QPushButton { background: transparent; border: 1px solid #2C2C36; color: #6B7280; "
            "border-radius: 6px; padding: 4px 12px; font-size: 11px; }"
            "QPushButton:hover { border-color: #00E5FF; color: #00E5FF; }"
        )
        diary_btn.clicked.connect(self._on_view_diary_file)
        fb_layout.addWidget(diary_btn)
        root.addWidget(filter_bar)

        # ── Tab container ─────────────────────────────────────────────────
        self._tabs = QTabWidget()
        self._tabs.setStyleSheet("""
            QTabWidget::pane { border: none; background: #0E0E1A; }
            QTabBar::tab {
                background: #111118;
                color: #6B7280;
                padding: 10px 20px;
                font-size: 11px;
                font-weight: 600;
                border-right: 1px solid #2C2C36;
            }
            QTabBar::tab:selected {
                background: #1A1A2A;
                color: #00E5FF;
                border-bottom: 2px solid #00E5FF;
            }
            QTabBar::tab:hover { color: #E0E0E0; }
        """)
        root.addWidget(self._tabs, stretch=1)

        # ── Tab 1: Intake ─────────────────────────────────────────────────
        self._tabs.addTab(self._build_intake_tab(), "⨁  INTAKE")

        # ── Tab 2: Graph ─────────────────────────────────────────────────
        self._dependency_view = DependencyView(self._tm)
        self._tabs.addTab(self._dependency_view, "🕸  GRAPH")

        # ── Tab 3: Board ─────────────────────────────────────────────────
        self._kanban = KanbanBoard(self._tm)
        self._tabs.addTab(self._kanban, "📋  BOARD")

        # ── Tab 4: Agenda ────────────────────────────────────────────────
        self._agenda = AgendaView(self._tm)
        self._tabs.addTab(self._agenda, "⏳  AGENDA")

        # ── Tab 5: Diary ─────────────────────────────────────────────────
        self._diary_audit = DiaryAuditView(self._tm)
        self._tabs.addTab(self._diary_audit, "📖  DIARY")

        # Connect signals
        self._agenda.task_edit_requested.connect(self._on_edit_task)
        self._kanban.task_edit_requested.connect(self._on_edit_task)
        self._dependency_view.task_edit_requested.connect(self._on_edit_task)

        from core.service_locator import ServiceLocator
        bus = ServiceLocator().get("bus")
        if bus:
            bus.subscribe("tasks_updated", lambda _: self.refresh())

    # ------------------------------------------------------------------
    # Intake Tab builder
    # ------------------------------------------------------------------

    def _build_intake_tab(self) -> QWidget:
        tab = QWidget()
        layout = QHBoxLayout(tab)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(1)
        splitter.setChildrenCollapsible(False)

        # ── Left: Manual Task Form ─────────────────────────────────────
        manual_panel = self._build_manual_panel()
        splitter.addWidget(manual_panel)

        # ── Right: AI Import ──────────────────────────────────────────
        ai_panel = self._build_ai_panel()
        splitter.addWidget(ai_panel)

        splitter.setSizes([500, 460])
        layout.addWidget(splitter)
        return tab

    def _build_manual_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("IntakeManualPanel")
        panel.setStyleSheet(
            "QFrame#IntakeManualPanel { background: #0E0E1A; border-right: 1px solid #2C2C36; }"
        )
        p_layout = QVBoxLayout(panel)
        p_layout.setContentsMargins(28, 24, 28, 24)
        p_layout.setSpacing(0)

        title = QLabel("⨁  QUICK TASK")
        title.setStyleSheet(
            "color: #00E5FF; font-size: 10px; font-weight: 800; letter-spacing: 2px;"
        )
        p_layout.addWidget(title)
        p_layout.addSpacing(4)

        subtitle = QLabel("Create a task manually. Use @context or #topic tags.")
        subtitle.setStyleSheet("color: #6B7280; font-size: 11px; margin-bottom: 16px;")
        p_layout.addWidget(subtitle)
        p_layout.addSpacing(16)

        open_form_btn = QPushButton("＋  Open Full Task Form")
        open_form_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #00E5FF, stop:1 #7000FF);
                border: none;
                border-radius: 8px;
                color: #000;
                font-weight: 800;
                font-size: 13px;
                padding: 14px 32px;
            }
            QPushButton:hover { opacity: 0.9; }
        """)
        open_form_btn.clicked.connect(self._on_new_task_from_intake)
        p_layout.addWidget(open_form_btn)
        p_layout.addSpacing(32)

        # Project list summary
        proj_hdr = QLabel("ACTIVE PROJECTS")
        proj_hdr.setStyleSheet(
            "color: #4B5563; font-size: 10px; font-weight: 700; letter-spacing: 1.5px;"
        )
        p_layout.addWidget(proj_hdr)
        p_layout.addSpacing(8)

        self._proj_summary_layout = QVBoxLayout()
        self._proj_summary_layout.setSpacing(4)
        p_layout.addLayout(self._proj_summary_layout)

        p_layout.addStretch()
        self._refresh_proj_summary()
        return panel

    def _refresh_proj_summary(self):
        while self._proj_summary_layout.count():
            item = self._proj_summary_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for proj in self._tm.all_projects:
            active = [t for t in proj.tasks if t.status not in ("done", "archived")]
            total = len(proj.tasks)
            done_count = sum(1 for t in proj.tasks if t.status == "done")

            row = QFrame()
            row.setStyleSheet(
                "QFrame { background: #111118; border-radius: 6px; border: 1px solid #2C2C36; "
                "padding: 6px 10px; }"
            )
            row_l = QHBoxLayout(row)
            row_l.setContentsMargins(8, 6, 8, 6)

            name_lbl = QLabel(proj.project_name or "Unnamed Project")
            name_lbl.setStyleSheet("color: #E0E0E0; font-size: 12px; font-weight: 600;")
            row_l.addWidget(name_lbl, stretch=1)

            pct = int(done_count / total * 100) if total else 0
            stat_lbl = QLabel(f"{done_count}/{total}  {pct}%")
            stat_lbl.setStyleSheet("color: #6B7280; font-size: 11px;")
            row_l.addWidget(stat_lbl)

            self._proj_summary_layout.addWidget(row)

    def _build_ai_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("IntakeAIPanel")
        panel.setStyleSheet("QFrame#IntakeAIPanel { background: #0A0A14; }")
        p_layout = QVBoxLayout(panel)
        p_layout.setContentsMargins(28, 24, 28, 24)
        p_layout.setSpacing(12)

        # Header
        ai_title = QLabel("🤖  AI PROJECT IMPORT")
        ai_title.setStyleSheet(
            "color: #7000FF; font-size: 10px; font-weight: 800; letter-spacing: 2px;"
        )
        p_layout.addWidget(ai_title)

        ai_sub = QLabel(
            "Paste a JSON project breakdown generated by an LLM.\n"
            "The system will validate, remap UUIDs, check for cycles, and import automatically."
        )
        ai_sub.setWordWrap(True)
        ai_sub.setStyleSheet("color: #6B7280; font-size: 11px; line-height: 1.4;")
        p_layout.addWidget(ai_sub)

        # Schema hint
        hint_frame = QFrame()
        hint_frame.setStyleSheet(
            "QFrame { background: #0D0D1A; border: 1px solid #2C2C36; border-radius: 6px; }"
        )
        hint_l = QVBoxLayout(hint_frame)
        hint_l.setContentsMargins(12, 10, 12, 10)
        hint_lbl = QLabel(
            '<b style="color:#4B5563">Expected schema:</b><br>'
            '<code style="color:#9CA3AF; font-size:10px">'
            '{ "project_name": "...", "tasks": [<br>'
            '&nbsp;&nbsp;{ "id": "t1", "title": "...", "blocked_by": [] },<br>'
            '&nbsp;&nbsp;{ "id": "t2", "title": "...", "blocked_by": ["t1"] }<br>'
            ']}'
            "</code>"
        )
        hint_lbl.setTextFormat(Qt.RichText)
        hint_l.addWidget(hint_lbl)
        p_layout.addWidget(hint_frame)

        # JSON input
        self._ai_input = QPlainTextEdit()
        self._ai_input.setPlaceholderText("Paste AI-generated project JSON here…")
        self._ai_input.setStyleSheet("""
            QPlainTextEdit {
                background: #0E0E1A;
                border: 1px solid #2C2C36;
                border-radius: 8px;
                padding: 12px;
                color: #A0A0A0;
                font-family: monospace;
                font-size: 11px;
            }
            QPlainTextEdit:focus { border-color: #7000FF; }
        """)
        p_layout.addWidget(self._ai_input, stretch=1)

        # Status label
        self._ai_status = QLabel("")
        self._ai_status.setWordWrap(True)
        self._ai_status.setStyleSheet("font-size: 11px; color: #6B7280;")
        p_layout.addWidget(self._ai_status)

        # Import button
        import_btn = QPushButton("⬇  Import Project")
        import_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #7000FF, stop:1 #00E5FF);
                border: none;
                border-radius: 8px;
                color: #FFFFFF;
                font-weight: 800;
                font-size: 13px;
                padding: 12px 28px;
            }
            QPushButton:hover { opacity: 0.9; }
        """)
        import_btn.clicked.connect(self._on_ai_import)
        p_layout.addWidget(import_btn)

        return panel

    # ------------------------------------------------------------------
    # AI Import handler
    # ------------------------------------------------------------------

    def _on_ai_import(self):
        text = self._ai_input.toPlainText().strip()
        if not text:
            self._ai_status.setText("⚠️ Nothing to import — paste a JSON payload first.")
            self._ai_status.setStyleSheet("color: #F59E0B; font-size: 11px;")
            return

        self._ai_status.setText("🔄  Validating…")
        self._ai_status.setStyleSheet("color: #6B7280; font-size: 11px;")

        projects, err = AIIngestionService.ingest(text)
        if err:
            self._ai_status.setText(f"❌  {err}")
            self._ai_status.setStyleSheet("color: #EF4444; font-size: 11px;")
            return

        for proj in projects:
            self._tm.create_project(proj)

        count = sum(len(p.tasks) for p in projects)
        self._ai_status.setText(
            f"✅  Imported {len(projects)} project(s) with {count} task(s). "
            "Switch to Graph or Board to view."
        )
        self._ai_status.setStyleSheet("color: #10B981; font-size: 11px;")
        self._ai_input.clear()
        self._refresh_proj_summary()
        # Switch to Graph tab automatically
        self._tabs.setCurrentIndex(1)

    # ------------------------------------------------------------------
    # Edit / create task
    # ------------------------------------------------------------------

    def _on_new_task_from_intake(self):
        from apps.tasks.ui.task_detail_dialog import TaskDetailDialog
        from core.service_locator import ServiceLocator
        bus = ServiceLocator().get("bus")
        dialog = TaskDetailDialog(self._tm, bus, parent=self.window())
        if dialog.exec():
            self.refresh()

    def _on_edit_task(self, task_id: str, initial_status: str = None):
        task = self._tm.get_task(task_id) if task_id else None
        from apps.tasks.ui.task_detail_dialog import TaskDetailDialog
        from core.service_locator import ServiceLocator
        bus = ServiceLocator().get("bus")
        dialog = TaskDetailDialog(
            self._tm, bus, task=task, prefill_status=initial_status, parent=self.window()
        )
        if dialog.exec():
            self.refresh()
            if bus:
                bus.publish("status_message", {"message": "Task saved.", "timeout": 2500})

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------

    def _on_query_changed(self):
        q = self._search_input.text()
        s = self._sort_toggle.isChecked()
        self._agenda.refresh(filter_text=q, sort_by_date=s)
        self._kanban.refresh(filter_text=q, sort_by_date=s)
        self._dependency_view.refresh(filter_text=q, sort_by_date=s)

    def refresh(self):
        q = self._search_input.text()
        s = self._sort_toggle.isChecked()
        self._agenda.refresh(filter_text=q, sort_by_date=s)
        self._kanban.refresh(filter_text=q, sort_by_date=s)
        self._dependency_view.refresh(filter_text=q, sort_by_date=s)
        self._diary_audit.refresh()
        self._refresh_proj_summary()

    # ------------------------------------------------------------------
    # Utilities
    # ------------------------------------------------------------------

    def _on_view_diary_file(self):
        path = self._tm.diary_path
        if not path.exists():
            QMessageBox.information(self, "Diary", "No diary entries yet.")
            return
        if os.name == "nt":
            os.startfile(str(path))
        else:
            subprocess.run(["open", str(path)])
