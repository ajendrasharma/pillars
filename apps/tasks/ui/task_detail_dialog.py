from __future__ import annotations

import os
import re
from datetime import date
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit, 
    QPushButton, QFrame, QScrollArea, QComboBox, QDateEdit, QFileDialog, QMessageBox, QWidget
)
from PySide6.QtCore import Qt, Signal, QDate

from apps.tasks.models.task_model import Task, LinkedFile
from apps.tasks.controllers.task_manager import TaskManager

class TaskDetailDialog(QDialog):
    """Modal view for creating/editing tasks."""
    
    task_saved = Signal(Task)
    
    def __init__(self, task_manager: TaskManager, event_bus, task: Task | None = None, prefill_date: date | None = None, prefill_status: str | None = None, parent=None):
        super().__init__(parent)
        self._tm = task_manager
        self._bus = event_bus
        self._current_task = task
        self.setWindowTitle("Task Detail")
        self.setMinimumWidth(450)
        self.setStyleSheet("""
            QDialog { background: #0e0e1a; }
            QLabel { color: #fff; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        # Header
        hdr = QLabel("💿  TASK DETAIL" if task else "✨  NEW TASK")
        hdr.setStyleSheet("color: #00f0ff; font-weight: 700; font-size: 11px; letter-spacing: 1.5px;")
        layout.addWidget(hdr)

        # Title (Editable)
        self._title_input = QTextEdit()
        self._title_input.setPlaceholderText("Task Title ([@context] or [#topic] required)")
        self._title_input.setMaximumHeight(60)
        self._title_input.setStyleSheet("background: #11111a; border: 1px solid #2c2c36; font-size: 18px; font-weight: 700; color: #fff;")
        layout.addWidget(self._title_input)

        # Priority & status row
        row1 = QHBoxLayout()
        self._prio_combo = QComboBox()
        self._prio_combo.addItems(["NONE", "LOW", "MEDIUM", "HIGH"])
        self._prio_combo.setStyleSheet("background: #1a1a2a; border-radius: 4px; padding: 4px; color: #e0e0e0;")
        row1.addWidget(QLabel("Priority:"))
        row1.addWidget(self._prio_combo)
        
        self._status_combo = QComboBox()
        statuses = ["in_line", "active", "on_hold", "done"]
        self._status_combo.addItems(statuses)
        self._status_combo.setStyleSheet("background: #1a1a2a; border-radius: 4px; padding: 4px; color: #e0e0e0;")
        row1.addWidget(QLabel("Status:"))
        row1.addWidget(self._status_combo)
        
        if prefill_status and not task and prefill_status in statuses:
            self._status_combo.setCurrentIndex(statuses.index(prefill_status))
        
        row1.addStretch()
        layout.addLayout(row1)
        
        # Due Date section
        self._date_container = QWidget()
        date_layout = QHBoxLayout(self._date_container)
        date_layout.setContentsMargins(0, 0, 0, 0)
        
        date_layout.addWidget(QLabel("Due Date:"))
        self._due_date_edit = QDateEdit()
        self._due_date_edit.setCalendarPopup(True)
        self._due_date_edit.setStyleSheet("""
            QDateEdit { background: #1a1a2a; border-radius: 4px; padding: 4px; color: #e0e0e0; }
        """)
        
        self._clear_date_btn = QPushButton("✖")
        self._clear_date_btn.setFixedSize(20, 20)
        self._clear_date_btn.setStyleSheet("background: transparent; color: #ff4444; border: none; font-weight: bold;")
        self._clear_date_btn.clicked.connect(lambda: self._due_date_edit.setDate(QDate(2000, 1, 1)))
        
        date_layout.addWidget(self._due_date_edit)
        date_layout.addWidget(self._clear_date_btn)
        date_layout.addStretch()
        layout.addWidget(self._date_container)
        
        # Edit Date toggle mechanics (initially visible unless summoned from calendar)
        self._edit_date_btn = QPushButton("📆 Edit Due Date")
        self._edit_date_btn.setStyleSheet("color: #58a6ff; background: transparent; border: none; text-align: left;")
        self._edit_date_btn.clicked.connect(self._toggle_date_edit)
        self._edit_date_btn.hide()
        layout.addWidget(self._edit_date_btn)

        # Description
        desc_hdr = QLabel("DESCRIPTION")
        desc_hdr.setStyleSheet("color: #58a6ff; font-size: 10px; font-weight: 700;")
        layout.addWidget(desc_hdr)
        self._desc_editor = QTextEdit()
        self._desc_editor.setPlaceholderText("Add more details…")
        self._desc_editor.setStyleSheet("background: #1a1a2a; border: 1px solid #2c2c36; border-radius: 8px; padding: 8px; color: #d0d0d0;")
        layout.addWidget(self._desc_editor)

        # Linked Files
        files_hdr_layout = QHBoxLayout()
        files_hdr_layout.setContentsMargins(0, 10, 0, 0)
        files_hdr = QLabel("PARA LINKED FILES")
        files_hdr.setStyleSheet("color: #00f0ff; font-size: 10px; font-weight: 700;")
        files_hdr_layout.addWidget(files_hdr)
        
        link_file_btn = QPushButton("📄 Link File")
        link_file_btn.setStyleSheet("""
            QPushButton { background: transparent; border: 1px dashed #00f0ff; color: #00f0ff; 
                          border-radius: 4px; padding: 2px 8px; font-size: 10px;}
            QPushButton:hover { background: #00f0ff22; }
        """)
        link_file_btn.clicked.connect(lambda: self._link_para_resource("file"))
        
        link_folder_btn = QPushButton("📁 Link Folder")
        link_folder_btn.setStyleSheet("""
            QPushButton { background: transparent; border: 1px dashed #00f0ff; color: #00f0ff; 
                          border-radius: 4px; padding: 2px 8px; font-size: 10px;}
            QPushButton:hover { background: #00f0ff22; }
        """)
        link_folder_btn.clicked.connect(lambda: self._link_para_resource("folder"))
        
        files_hdr_layout.addStretch()
        files_hdr_layout.addWidget(link_file_btn)
        files_hdr_layout.addWidget(link_folder_btn)
        layout.addLayout(files_hdr_layout)

        # Files scroll area
        self._files_container = QWidget()
        self._files_layout = QVBoxLayout(self._files_container)
        self._files_layout.setContentsMargins(0, 0, 0, 0)
        self._files_layout.setSpacing(6)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self._files_container)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        layout.addWidget(scroll)

        # Bottom buttons
        btn_layout = QHBoxLayout()
        cancel_btn = QPushButton("CANCEL")
        cancel_btn.setStyleSheet("background: #2c2c36; color: white; padding: 12px; border-radius: 6px;")
        cancel_btn.clicked.connect(self.reject)
        
        save_btn = QPushButton("💾 SAVE PROJECT" if task else "🚀 CREATE TASK")
        save_btn.setStyleSheet("""
            QPushButton { background: #00f0ff; border: none; border-radius: 6px; 
                          color: #000; font-weight: 700; padding: 12px; }
            QPushButton:hover { background: #00c8dc; }
        """)
        save_btn.clicked.connect(self._save_changes)
        
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)

        self._populate(prefill_date)
        
    def _toggle_date_edit(self):
        self._date_container.setVisible(not self._date_container.isVisible())
        self._edit_date_btn.setVisible(not self._edit_date_btn.isVisible())

    def _populate(self, prefill_date: date | None):
        if self._current_task:
            self._title_input.setPlainText(self._current_task.title)
            self._prio_combo.setCurrentText(self._current_task.priority.upper())
            self._status_combo.setCurrentText(self._current_task.status)
            self._desc_editor.setPlainText(self._current_task.description or "")
            
            if self._current_task.due_date:
                d = self._current_task.due_date
                self._due_date_edit.setDate(QDate(d.year, d.month, d.day))
            else:
                self._due_date_edit.setDate(QDate(2000, 1, 1))
                
            for lf in self._current_task.linked_files:
                self._add_file_row(lf)
        else:
            self._due_date_edit.setDate(QDate(2000, 1, 1))

        if prefill_date:
            self._due_date_edit.setDate(QDate(prefill_date.year, prefill_date.month, prefill_date.day))
            # Hide redundant due date picker if summoned from calendar prefill
            self._date_container.hide()
            self._edit_date_btn.show()

    def _add_file_row(self, lf: LinkedFile):
        row = QFrame()
        row.setStyleSheet("background: #11111a; border-radius: 6px; border: 1px solid #2c2c36;")
        rl = QHBoxLayout(row)
        rl.setContentsMargins(8, 4, 8, 4)
        
        name = os.path.basename(lf.path)
        lbl = QLabel(name)
        lbl.setStyleSheet("color: #c0c0c0; font-size: 12px; border: none;")
        rl.addWidget(lbl, stretch=1)
        
        jump_btn = QPushButton("🔎")
        jump_btn.setFixedSize(24, 24)
        jump_btn.clicked.connect(lambda: self._bus.publish("task_highlight_file", {"path": lf.path}))
        
        rl.addWidget(jump_btn)
        self._files_layout.addWidget(row)

    def _link_para_resource(self, mode="file"):
        if not self._current_task:
            QMessageBox.warning(self, "Save Required", "Please save the task first before linking resources.")
            return
            
        from core.service_locator import ServiceLocator
        config = ServiceLocator().get("config")
        
        # Start at PARA base dir if possible
        base_dir = os.path.expanduser("~")
        if config:
            base_dir = config.get("para.base_dir", base_dir)
        
        if not os.path.isdir(base_dir):
            base_dir = os.path.expanduser("~")
        
        if mode == "folder":
            path = QFileDialog.getExistingDirectory(self, "Link PARA Folder", base_dir)
        else:
            path, _ = QFileDialog.getOpenFileName(self, "Link PARA File", base_dir, "All Files (*)")

        if path:
            # ENFORCE BOUNDARY: Must be within para.base_dir
            path = os.path.normpath(path)
            base_dir = os.path.normpath(base_dir)
            
            from pathlib import Path
            try:
                # Use is_relative_to if available (Python 3.9+)
                is_within = Path(path).is_relative_to(Path(base_dir))
            except AttributeError:
                # Fallback for older python
                is_within = os.path.commonpath([path, base_dir]) == base_dir

            if not is_within:
                QMessageBox.critical(self, "Access Denied", 
                    f"Selected file is outside your PARA workspace.\n\n"
                    f"Allowed Root: {base_dir}\n"
                    f"Selected: {path}\n\n"
                    "Please move the file into PARA first.")
                return

            from apps.tasks.controllers.file_linker import FileLinker
            linker = FileLinker(self._tm, self._bus)
            if linker.link_file(self._current_task.task_id, path):
                self._current_task = self._tm.get_task(self._current_task.task_id)
                self._add_file_row(self._current_task.linked_files[-1])
            else:
                QMessageBox.warning(self, "Link Failed", "Could not link file. Ensure it is not already linked.")

    def _save_changes(self):
        title_text = self._title_input.toPlainText().strip()
        desc_text = self._desc_editor.toPlainText().strip()
        
        if not title_text:
            QMessageBox.warning(self, "Validation", "Title cannot be empty.")
            return

        combined_text = title_text + " " + desc_text
        calculated_tags = list(set(re.findall(r'[@#]\w+', combined_text)))
        
        if not calculated_tags:
            msgBox = QMessageBox(self)
            msgBox.setWindowTitle("Missing Context Tags")
            msgBox.setText("Professional GTD tracking requires context. Please add a Context (@) or Topic (#) tag.")
            btn_go_back = msgBox.addButton("Go Back", QMessageBox.RejectRole)
            btn_save_anyway = msgBox.addButton("Save Anyway", QMessageBox.AcceptRole)
            msgBox.exec()
            
            if msgBox.clickedButton() == btn_go_back:
                return
                
        chosen_date = self._due_date_edit.date()
        d_val = None
        if chosen_date.year() != 2000:
            d_val = date(chosen_date.year(), chosen_date.month(), chosen_date.day())

        if self._current_task:
            self._current_task.tags = calculated_tags
            self._current_task.title = title_text
            self._current_task.description = desc_text
            self._current_task.priority = self._prio_combo.currentText().lower()
            self._current_task.status = self._status_combo.currentText()
            self._current_task.due_date = d_val
            self._tm.update_task(self._current_task)
            self.task_saved.emit(self._current_task)
        else:
            new_task = Task(
                title=title_text,
                description=desc_text,
                tags=calculated_tags,
                priority=self._prio_combo.currentText().lower(),
                status=self._status_combo.currentText(),
                due_date=d_val
            )
            self._tm.create_task(new_task)
            self.task_saved.emit(new_task)

        self.accept()
