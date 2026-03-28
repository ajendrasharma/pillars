from __future__ import annotations

import os
import subprocess
from datetime import date
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QScrollArea, QPushButton, QTextEdit
)
from PySide6.QtCore import Qt

from apps.tasks.models.task_model import Task
from apps.tasks.controllers.task_manager import TaskManager


class DiaryView(QFrame):
    """30% Split View tracking calendar interactions."""

    def __init__(self, task_manager: TaskManager, parent=None):
        super().__init__(parent)
        self._tm = task_manager
        self.setObjectName("DiaryView")
        self.setStyleSheet("""
            #DiaryView {
                background: #0e0e1a;
                border: 1px solid #2c2c36;
                border-radius: 10px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.hdr = QLabel("📓  DIARY & AGENDA")
        self.hdr.setStyleSheet("color: #00f0ff; font-weight: 700; font-size: 11px; letter-spacing: 1px;")
        layout.addWidget(self.hdr)

        self.content_area = QScrollArea()
        self.content_area.setWidgetResizable(True)
        self.content_area.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        self.inner_widget = QWidget()
        self.inner_layout = QVBoxLayout(self.inner_widget)
        self.inner_layout.setContentsMargins(0, 0, 0, 0)
        self.inner_layout.setAlignment(Qt.AlignTop)
        
        self.content_area.setWidget(self.inner_widget)
        layout.addWidget(self.content_area, stretch=1)
        
        self._show_empty("Select a date or task on the calendar to view notes.")

    def _clear_layout(self):
        """Robustly clear all items from the diary view's inner layout."""
        while self.inner_layout.count():
            item = self.inner_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
            elif item.layout():
                # Recursively clear sub-layouts if any exist
                self._clear_sub_layout(item.layout())

    def _clear_sub_layout(self, layout):
        """Recursively clear all children from a sub-layout."""
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
            elif item.layout():
                self._clear_sub_layout(item.layout())

    def _show_empty(self, msg: str):
        self._clear_layout()
        lbl = QLabel(msg)
        lbl.setStyleSheet("color: #7000ff; font-size: 13px; font-weight: 600; text-align: center;")
        lbl.setWordWrap(True)
        self.inner_layout.addWidget(lbl)

    def on_date_selected(self, d: date):
        self._clear_layout()
        self.hdr.setText(f"📓  AGENDA: {d.strftime('%b %d, %Y')}")
        
        tasks_today = [t for t in self._tm.list_tasks() if t.due_date == d]
        if not tasks_today:
            self._show_empty("Your schedule is clear for this day.")
            return
            
        for t in tasks_today:
            self._add_task_details(t)
            # Add a subtle separator between tasks in agenda
            line = QFrame()
            line.setFrameShape(QFrame.HLine)
            line.setStyleSheet("background: #00f0ff; max-height: 1px; margin: 10px 0;")
            self.inner_layout.addWidget(line)
            
    def on_task_selected(self, task: Task):
        self._clear_layout()
        self.hdr.setText("📓  TASK DETAILS")
        self._add_task_details(task)

    def _add_task_details(self, task: Task):
        # Header Row: Title + Status
        title_lbl = QLabel(task.title)
        title_lbl.setStyleSheet("color: #fff; font-size: 16px; font-weight: 800; padding: 4px 0;")
        title_lbl.setWordWrap(True)
        self.inner_layout.addWidget(title_lbl)
        
        # Meta Row: Priority & Status Badges
        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        
        # Priority Badge
        p_col = "#ff4444" if task.priority == "high" else ("#ffbb33" if task.priority == "medium" else "#00C851")
        p_lbl = QLabel(task.priority.upper())
        p_lbl.setStyleSheet(f"background: {p_col}22; color: {p_col}; padding: 2px 8px; border-radius: 4px; border: 1px solid {p_col}; font-size: 10px; font-weight: 700;")
        meta_row.addWidget(p_lbl)
        
        # Status Badge
        s_lbl = QLabel(task.status.replace("_", " ").upper())
        s_lbl.setStyleSheet("background: #11111a; color: #58a6ff; padding: 2px 8px; border-radius: 4px; border: 1px solid #2c2c36; font-size: 10px; font-weight: 700;")
        meta_row.addWidget(s_lbl)
        
        meta_row.addStretch()
        self.inner_layout.addLayout(meta_row)
        
        # Deadline
        if task.due_date:
            due_lbl = QLabel(f"📅 Deadline: {task.due_date.strftime('%B %d, %Y')}")
            due_lbl.setStyleSheet("color: #a0a0a0; font-size: 12px; font-weight: 500; margin-top: 4px;")
            self.inner_layout.addWidget(due_lbl)
            
        # Tags Container
        if task.tags:
            self.inner_layout.addSpacing(4)
            t_row = QHBoxLayout()
            t_row.setSpacing(4)
            for tag in task.tags:
                lbl = QLabel(tag)
                lbl.setStyleSheet("color: #00f0ff; font-size: 11px; font-weight: 600; padding-right: 4px;")
                t_row.addWidget(lbl)
            t_row.addStretch()
            self.inner_layout.addLayout(t_row)
            
        # Description
        if task.description:
            self.inner_layout.addSpacing(14)
            desc_hdr = QLabel("RESEARCH NOTES")
            desc_hdr.setStyleSheet("color: #58a6ff; font-size: 10px; font-weight: 800; letter-spacing: 0.5px;")
            self.inner_layout.addWidget(desc_hdr)
            
            box = QTextEdit()
            box.setReadOnly(True)
            box.setPlainText(task.description)
            box.setStyleSheet("""
                QTextEdit {
                    background: #11111a; color: #ccc; border: 1px solid #2c2c36; 
                    border-radius: 8px; padding: 10px; line-height: 1.4;
                }
            """)
            box.setMinimumHeight(120)
            self.inner_layout.addWidget(box)
            
        # Resources
        if task.linked_files:
            self.inner_layout.addSpacing(18)
            files_hdr = QLabel("PARA LINKED RESOURCES")
            files_hdr.setStyleSheet("color: #00f0ff; font-size: 10px; font-weight: 800; letter-spacing: 0.5px;")
            self.inner_layout.addWidget(files_hdr)
            
            from core.service_locator import ServiceLocator
            bus = ServiceLocator().get("bus")
            
            for lf in task.linked_files:
                f_row = QHBoxLayout()
                f_row.setSpacing(4)
                
                open_btn = QPushButton(f"🔗  {os.path.basename(lf.path)}")
                open_btn.setToolTip(f"Open: {lf.path}")
                open_btn.setStyleSheet("""
                    QPushButton { background: #1a1a2a; border: 1px solid #2c2c36; color: #e0e0e0; 
                                  text-align: left; padding: 8px; border-top-left-radius: 6px; border-bottom-left-radius: 6px; }
                    QPushButton:hover { background: #242434; border-color: #58a6ff; }
                """)
                open_btn.clicked.connect(lambda _, p=lf.path: os.startfile(p) if os.name == 'nt' else subprocess.call(['open', p]))
                
                jump_btn = QPushButton("🔎")
                jump_btn.setToolTip("Show in PARA Explorer")
                jump_btn.setFixedSize(36, 36)
                jump_btn.setStyleSheet("""
                    QPushButton { background: #1a1a2a; border: 1px solid #2c2c36; color: #00f0ff; 
                                  border-top-right-radius: 6px; border-bottom-right-radius: 6px; font-size: 14px; }
                    QPushButton:hover { background: #242434; border-color: #00f0ff; }
                """)
                
                # Interconnectivity jump
                if bus:
                    jump_btn.clicked.connect(lambda _, p=lf.path: bus.publish("task_highlight_file", {"path": p}))
                
                f_row.addWidget(open_btn, stretch=1)
                f_row.addWidget(jump_btn)
                f_row.setSpacing(0)
                self.inner_layout.addLayout(f_row)
                
        self.inner_layout.addStretch()
