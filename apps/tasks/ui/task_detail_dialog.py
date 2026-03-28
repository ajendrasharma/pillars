from __future__ import annotations

import os
import re
from datetime import date, datetime
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit, 
    QPushButton, QFrame, QScrollArea, QComboBox, QDateTimeEdit, QFileDialog, QMessageBox, QWidget, QGridLayout
)
from PySide6.QtCore import Qt, Signal, QDateTime

from apps.tasks.models.task_model import Task, LinkedFile
from apps.tasks.controllers.task_manager import TaskManager

class TaskDetailDialog(QDialog):
    """Modal view for creating/editing tasks with full scheduling."""
    
    task_saved = Signal(Task)
    
    def __init__(self, task_manager: TaskManager, event_bus, task: Task | None = None, prefill_date: date | None = None, prefill_status: str | None = None, parent=None):
        super().__init__(parent)
        self._tm = task_manager
        self._bus = event_bus
        self._current_task = task
        self.setWindowTitle("Task Detail")
        self.setMinimumWidth(500)
        self.setStyleSheet("""
            QDialog { background: #0E0E1A; border: 1px solid #2C2C36; }
            QLabel { color: #9CA3AF; font-size: 13px; margin-bottom: 4px; }
            QComboBox, QDateTimeEdit { 
                background: #1A1A2A; 
                border: 1px solid #2C2C36; 
                border-radius: 6px; 
                padding: 4px 8px; 
                color: #FFFFFF; 
                min-height: 28px;
            }
            QComboBox:hover, QDateTimeEdit:hover { border-color: #00E5FF; }
            QTextEdit#TitleInput { 
                background: transparent; 
                border: 1px solid transparent; 
                font-size: 20px; 
                font-weight: 700; 
                color: #FFFFFF; 
            }
            QTextEdit#TitleInput:focus { border-bottom: 1px solid #00E5FF; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        # ---------------------------------------------------------------------
        # Header Section
        # ---------------------------------------------------------------------
        header_layout = QVBoxLayout()
        header_layout.setSpacing(12)
        
        hdr = QLabel("PILLARS // TASK DETAIL" if task else "PILLARS // NEW TASK")
        hdr.setStyleSheet("color: #00E5FF; font-weight: 800; font-size: 10px; letter-spacing: 2px;")
        header_layout.addWidget(hdr)

        self._title_input = QTextEdit()
        self._title_input.setObjectName("TitleInput")
        self._title_input.setPlaceholderText("Untitled Task...")
        self._title_input.setMaximumHeight(80)
        header_layout.addWidget(self._title_input)
        layout.addLayout(header_layout)

        # ---------------------------------------------------------------------
        # Metadata Grid (Priority, Status, DateTime, Recurrence)
        # ---------------------------------------------------------------------
        meta_grid = QGridLayout()
        meta_grid.setSpacing(16)
        
        # Priority
        prio_layout = QVBoxLayout()
        prio_lbl = QLabel("PRIORITY")
        prio_layout.addWidget(prio_lbl)
        self._prio_combo = QComboBox()
        self._prio_combo.addItems(["NONE", "LOW", "MEDIUM", "HIGH"])
        prio_layout.addWidget(self._prio_combo)
        meta_grid.addLayout(prio_layout, 0, 0)
        
        # Status
        status_layout = QVBoxLayout()
        status_lbl = QLabel("STATUS")
        status_layout.addWidget(status_lbl)
        self._status_combo = QComboBox()
        statuses = ["in_line", "active", "on_hold", "done"]
        self._status_combo.addItems(statuses)
        status_layout.addWidget(self._status_combo)
        meta_grid.addLayout(status_layout, 0, 1)
        
        if prefill_status and not task and prefill_status in statuses:
            self._status_combo.setCurrentIndex(statuses.index(prefill_status))
            
        # DateTime Pickers
        date_group_layout = QVBoxLayout()
        date_group_layout.addWidget(QLabel("DUE DATE & TIME"))
        
        self._date_widget = QWidget()
        date_layout = QHBoxLayout(self._date_widget)
        date_layout.setContentsMargins(0, 0, 0, 0)
        date_layout.setSpacing(8)
        
        self._due_date_edit = QDateTimeEdit()
        self._due_date_edit.setCalendarPopup(True)
        # Display as date and time cleanly
        self._due_date_edit.setDisplayFormat("yyyy-MM-dd HH:mm")
        date_layout.addWidget(self._due_date_edit, stretch=1)
        
        self._clear_date_btn = QPushButton("✖")
        self._clear_date_btn.setFixedSize(28, 28)
        self._clear_date_btn.setStyleSheet("background: #2C2C36; color: #FF4444; border: none; border-radius: 4px; font-weight: bold;")
        self._clear_date_btn.clicked.connect(lambda: self._due_date_edit.setDateTime(QDateTime(2000, 1, 1, 0, 0, 0)))
        date_layout.addWidget(self._clear_date_btn)
        
        date_group_layout.addWidget(self._date_widget)
        meta_grid.addLayout(date_group_layout, 1, 0)
        
        # Recurrence Dropdown
        rec_layout = QVBoxLayout()
        rec_layout.addWidget(QLabel("RECURRENCE"))
        self._recurrence_combo = QComboBox()
        self._recurrence_combo.addItems(["Does not repeat", "Daily", "Weekly", "Monthly"])
        self._recurrence_combo.currentTextChanged.connect(self._on_recurrence_changed)
        rec_layout.addWidget(self._recurrence_combo)
        meta_grid.addLayout(rec_layout, 1, 1)

        # Weekly pills layout (Revealed only when Weekly is selected)
        self._weekly_widget = QWidget()
        weekly_layout = QHBoxLayout(self._weekly_widget)
        weekly_layout.setContentsMargins(0, 0, 0, 0)
        weekly_layout.setSpacing(4)
        
        self._day_pills = {}
        for day_code in ['SU', 'MO', 'TU', 'WE', 'TH', 'FR', 'SA']:
            pill = QPushButton(day_code[:1])
            pill.setCheckable(True)
            pill.setFixedSize(30, 30)
            pill.setProperty("day_code", day_code)
            pill.setStyleSheet("""
                QPushButton { background: #2A2D35; border: none; border-radius: 15px; color: #9CA3AF; font-weight: bold; }
                QPushButton:checked { background: #00E5FF; color: #FFFFFF; }
            """)
            weekly_layout.addWidget(pill)
            self._day_pills[day_code] = pill
            
        weekly_layout.addStretch()
        self._weekly_widget.hide()
        
        # Append Weekly layout to grid spanning 2 columns
        meta_grid.addWidget(self._weekly_widget, 2, 0, 1, 2)
        
        layout.addLayout(meta_grid)

        # ---------------------------------------------------------------------
        # Description
        # ---------------------------------------------------------------------
        desc_box = QVBoxLayout()
        desc_hdr = QLabel("DESCRIPTION")
        desc_hdr.setStyleSheet("color: #00E5FF; font-size: 10px; font-weight: 800; letter-spacing: 1px;")
        desc_box.addWidget(desc_hdr)
        desc_box.setSpacing(8)
        
        self._desc_editor = QTextEdit()
        self._desc_editor.setPlaceholderText("Add notes, context, or links here...")
        self._desc_editor.setStyleSheet("""
            QTextEdit {
                background: #1A1A2A; 
                border: 1px solid #2C2C36; 
                border-radius: 8px; 
                padding: 12px; 
                color: #D0D0D0;
                selection-background-color: #00E5FF;
                selection-color: #000000;
            }
        """)
        desc_box.addWidget(self._desc_editor)
        layout.addLayout(desc_box)

        # ---------------------------------------------------------------------
        # Linked Files
        # ---------------------------------------------------------------------
        files_box = QVBoxLayout()
        files_hdr_layout = QHBoxLayout()
        files_hdr = QLabel("PARA LINKED FILES")
        files_hdr.setStyleSheet("color: #00E5FF; font-size: 10px; font-weight: 800; letter-spacing: 1px;")
        files_hdr_layout.addWidget(files_hdr)
        files_hdr_layout.addStretch()
        
        link_style = """
            QPushButton { 
                background: #2A2D35; 
                border: none; 
                color: #00E5FF; 
                border-radius: 6px; 
                padding: 4px 12px; 
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover { background: #353942; color: #58EFFF; }
        """
        
        link_file_btn = QPushButton("📄 LINK FILE")
        link_file_btn.setStyleSheet(link_style)
        link_file_btn.clicked.connect(lambda: self._link_para_resource("file"))
        
        link_folder_btn = QPushButton("📁 LINK FOLDER")
        link_folder_btn.setStyleSheet(link_style)
        link_folder_btn.clicked.connect(lambda: self._link_para_resource("folder"))
        
        files_hdr_layout.addWidget(link_file_btn)
        files_hdr_layout.addWidget(link_folder_btn)
        files_box.addLayout(files_hdr_layout)
        files_box.setSpacing(12)

        # Files scroll area
        self._files_container = QWidget()
        self._files_layout = QVBoxLayout(self._files_container)
        self._files_layout.setContentsMargins(0, 0, 0, 0)
        self._files_layout.setSpacing(8)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self._files_container)
        scroll.setMinimumHeight(100)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        files_box.addWidget(scroll)
        layout.addLayout(files_box)

        # ---------------------------------------------------------------------
        # Bottom Actions
        # ---------------------------------------------------------------------
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        
        cancel_btn = QPushButton("CANCEL")
        cancel_btn.setStyleSheet("""
            QPushButton { background: transparent; border: 1px solid #2C2C36; color: #FFFFFF; padding: 10px 24px; border-radius: 6px; font-weight: 600; }
            QPushButton:hover { background: #2C2C36; }
        """)
        cancel_btn.clicked.connect(self.reject)
        
        save_btn = QPushButton("Save Task")
        save_btn.setDefault(True)
        save_btn.setStyleSheet("""
            QPushButton { background: #00E5FF; border: none; border-radius: 6px; color: #000000; font-weight: 800; padding: 10px 32px; }
            QPushButton:hover { background: #00F0FF; }
        """)
        save_btn.clicked.connect(self._save_changes)
        
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)

        # ---------------------------------------------------------------------
        # Set Tab Order manually to meet UX requirement
        # ---------------------------------------------------------------------
        self.setTabOrder(self._title_input, self._prio_combo)
        self.setTabOrder(self._prio_combo, self._status_combo)
        self.setTabOrder(self._status_combo, self._due_date_edit)
        self.setTabOrder(self._due_date_edit, self._recurrence_combo)
        self.setTabOrder(self._recurrence_combo, self._desc_editor)
        self.setTabOrder(self._desc_editor, save_btn)

        self._populate(prefill_date)

    def _on_recurrence_changed(self, text: str):
        if text == "Weekly":
            self._weekly_widget.show()
        else:
            self._weekly_widget.hide()

    def _get_rrule_string(self) -> str | None:
        """Parses the UI recurrence fields into a standard RRULE string format."""
        rec = self._recurrence_combo.currentText()
        if rec == "Daily":
            return "RRULE:FREQ=DAILY"
        elif rec == "Weekly":
            checked = [k for k, v in self._day_pills.items() if v.isChecked()]
            if not checked:
                return "RRULE:FREQ=WEEKLY"
            return f"RRULE:FREQ=WEEKLY;BYDAY={','.join(checked)}"
        elif rec == "Monthly":
            return "RRULE:FREQ=MONTHLY"
        return None
        
    def _parse_rrule_string(self, rrule: str):
        """Pre-fills the UI recurrence dropdown and pill buttons based on DB state."""
        if not rrule:
            return
            
        if "FREQ=DAILY" in rrule:
            self._recurrence_combo.setCurrentText("Daily")
        elif "FREQ=MONTHLY" in rrule:
            self._recurrence_combo.setCurrentText("Monthly")
        elif "FREQ=WEEKLY" in rrule:
            self._recurrence_combo.setCurrentText("Weekly")
            # Parse BYDAY=TU,WE
            match = re.search(r'BYDAY=([A-Z,]+)', rrule)
            if match:
                days = match.group(1).split(",")
                for day in days:
                    if day in self._day_pills:
                        self._day_pills[day].setChecked(True)

    def _populate(self, prefill_date):
        if self._current_task:
            self._title_input.setPlainText(self._current_task.title)
            self._prio_combo.setCurrentText(self._current_task.priority.upper())
            self._status_combo.setCurrentText(self._current_task.status)
            self._desc_editor.setPlainText(self._current_task.description or "")
            
            if self._current_task.due_date:
                dt = self._current_task.due_date
                self._due_date_edit.setDateTime(QDateTime(dt.year, dt.month, dt.day, dt.hour, dt.minute, 0))
            else:
                self._due_date_edit.setDateTime(QDateTime(2000, 1, 1, 0, 0, 0))
                
            if getattr(self._current_task, "recurrence_rule", None):
                self._parse_rrule_string(self._current_task.recurrence_rule)
                
            for lf in self._current_task.linked_files:
                self._add_file_row(lf)
        else:
            # Default to today at noon for new tasks
            now = datetime.now()
            self._due_date_edit.setDateTime(QDateTime(now.year, now.month, now.day, 12, 0, 0))

        if prefill_date:
            # Override just the date if prefilled out of a calendar signal
            old_time = self._due_date_edit.time()
            self._due_date_edit.setDateTime(QDateTime(prefill_date.year, prefill_date.month, prefill_date.day, old_time.hour(), old_time.minute(), 0))

    def _add_file_row(self, lf: LinkedFile):
        row = QFrame()
        row.setStyleSheet("background: #11111A; border-radius: 6px; border: 1px solid #2C2C36;")
        rl = QHBoxLayout(row)
        rl.setContentsMargins(8, 4, 8, 4)
        
        name = os.path.basename(lf.path)
        lbl = QLabel(name)
        lbl.setStyleSheet("color: #C0C0C0; font-size: 12px; border: none;")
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
            path = os.path.normpath(path)
            base_dir = os.path.normpath(base_dir)
            
            from pathlib import Path
            try:
                is_within = Path(path).is_relative_to(Path(base_dir))
            except AttributeError:
                is_within = os.path.commonpath([path, base_dir]) == base_dir

            if not is_within:
                QMessageBox.critical(self, "Access Denied", 
                    f"Selected file is outside your PARA workspace.\n\nAllowed Root: {base_dir}\nSelected: {path}\n\nPlease move the file into PARA first.")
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
                
        chosen_dt = self._due_date_edit.dateTime()
        d_val = None
        if chosen_dt.date().year() != 2000:
            d_val = datetime(
                chosen_dt.date().year(), chosen_dt.date().month(), chosen_dt.date().day(),
                chosen_dt.time().hour(), chosen_dt.time().minute()
            )

        recurrence_rrule = self._get_rrule_string()

        if self._current_task:
            self._current_task.tags = calculated_tags
            self._current_task.title = title_text
            self._current_task.description = desc_text
            self._current_task.priority = self._prio_combo.currentText().lower()
            self._current_task.status = self._status_combo.currentText()
            self._current_task.due_date = d_val
            self._current_task.recurrence_rule = recurrence_rrule
            
            self._tm.update_task(self._current_task)
            self.task_saved.emit(self._current_task)
        else:
            new_task = Task(
                title=title_text,
                description=desc_text,
                tags=calculated_tags,
                priority=self._prio_combo.currentText().lower(),
                status=self._status_combo.currentText(),
                due_date=d_val,
                recurrence_rule=recurrence_rrule
            )
            self._tm.create_task(new_task)
            self.task_saved.emit(new_task)

        self.accept()
