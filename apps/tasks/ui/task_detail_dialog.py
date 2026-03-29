"""
TaskDetailDialog
================
Modal for creating and editing individual tasks.
Revamp: adds Dependencies section (blocked_by picker), Estimated Minutes
spinner, LinkedEntity support, and removes the AI import tab
(now in the dashboard Intake tab).
"""
from __future__ import annotations

import os
import re
from datetime import date, datetime
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit,
    QPushButton, QFrame, QScrollArea, QComboBox, QDateTimeEdit,
    QFileDialog, QMessageBox, QWidget, QGridLayout, QSpinBox,
    QListWidget, QListWidgetItem, QInputDialog, QMenu, QSplitter
)
from PySide6.QtCore import Qt, Signal, QDateTime, QPoint

from apps.tasks.models.task_model import Task, LinkedFile, LinkedEntity, Project
from apps.tasks.controllers.task_manager import TaskManager


class TaskDetailDialog(QDialog):
    """Modal view for creating/editing tasks."""

    task_saved = Signal(Task)

    def __init__(
        self,
        task_manager: TaskManager,
        event_bus,
        task: Task | None = None,
        prefill_date: date | None = None,
        prefill_status: str | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self._tm = task_manager
        self._bus = event_bus
        self._current_task = task
        self.setWindowTitle("Task Detail" if task else "New Task")
        self.setMinimumSize(560, 680)
        self.setStyleSheet("""
            QDialog { background: #0E0E1A; border: 1px solid #2C2C36; }
            QLabel { color: #9CA3AF; font-size: 13px; margin-bottom: 4px; }
            QComboBox, QDateTimeEdit, QSpinBox {
                background: #1A1A2A;
                border: 1px solid #2C2C36;
                border-radius: 6px;
                padding: 4px 8px;
                color: #FFFFFF;
                min-height: 28px;
            }
            QComboBox:hover, QDateTimeEdit:hover, QSpinBox:hover { border-color: #00E5FF; }
            QTextEdit#TitleInput {
                background: transparent;
                border: 1px solid transparent;
                font-size: 20px;
                font-weight: 700;
                color: #FFFFFF;
            }
            QTextEdit#TitleInput:focus { border-bottom: 1px solid #00E5FF; }
            QListWidget { background: #111118; border: 1px solid #2C2C36; border-radius: 6px; }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        # Scrollable body
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(24, 24, 24, 24)
        body_layout.setSpacing(20)
        scroll.setWidget(body)
        root.addWidget(scroll, stretch=1)

        # ── Section label helper ─────────────────────────────────────────
        def section_label(text: str) -> QLabel:
            lbl = QLabel(text)
            lbl.setStyleSheet(
                "color: #00E5FF; font-size: 10px; font-weight: 800; letter-spacing: 1.5px;"
            )
            return lbl

        # ── 1. Header ────────────────────────────────────────────────────
        hdr = QLabel("✏️  TASK DETAIL" if task else "➕  NEW TASK")
        hdr.setStyleSheet("color: #00E5FF; font-weight: 800; font-size: 10px; letter-spacing: 2px;")
        body_layout.addWidget(hdr)

        self._title_input = QTextEdit()
        self._title_input.setObjectName("TitleInput")
        self._title_input.setPlaceholderText("Untitled Task…")
        self._title_input.setMaximumHeight(80)
        body_layout.addWidget(self._title_input)

        # ── 2. Metadata grid ─────────────────────────────────────────────
        meta_grid = QGridLayout()
        meta_grid.setSpacing(14)

        # Priority
        p_col = QVBoxLayout()
        p_col.addWidget(QLabel("PRIORITY"))
        self._prio_combo = QComboBox()
        self._prio_combo.addItems(["NONE", "LOW", "MEDIUM", "HIGH"])
        p_col.addWidget(self._prio_combo)
        meta_grid.addLayout(p_col, 0, 0)

        # Status
        s_col = QVBoxLayout()
        s_col.addWidget(QLabel("STATUS"))
        self._status_combo = QComboBox()
        statuses = ["in_line", "active", "on_hold", "done"]
        self._status_combo.addItems(statuses)
        s_col.addWidget(self._status_combo)
        meta_grid.addLayout(s_col, 0, 1)
        if prefill_status and not task and prefill_status in statuses:
            self._status_combo.setCurrentIndex(statuses.index(prefill_status))

        # Due date
        dt_col = QVBoxLayout()
        dt_col.addWidget(QLabel("DUE DATE & TIME"))
        dt_row = QHBoxLayout()
        self._due_date_edit = QDateTimeEdit()
        self._due_date_edit.setCalendarPopup(True)
        self._due_date_edit.setDisplayFormat("yyyy-MM-dd HH:mm")
        dt_row.addWidget(self._due_date_edit, stretch=1)
        clear_date_btn = QPushButton("✖")
        clear_date_btn.setFixedSize(28, 28)
        clear_date_btn.setStyleSheet(
            "background: #2C2C36; color: #FF4444; border: none; border-radius: 4px; font-weight: bold;"
        )
        clear_date_btn.clicked.connect(
            lambda: self._due_date_edit.setDateTime(QDateTime(2000, 1, 1, 0, 0, 0))
        )
        dt_row.addWidget(clear_date_btn)
        dt_col.addLayout(dt_row)
        meta_grid.addLayout(dt_col, 1, 0)

        # Estimated minutes
        est_col = QVBoxLayout()
        est_col.addWidget(QLabel("ESTIMATED MINUTES"))
        self._est_spin = QSpinBox()
        self._est_spin.setRange(0, 9999)
        self._est_spin.setSingleStep(5)
        self._est_spin.setSuffix(" min")
        est_col.addWidget(self._est_spin)
        meta_grid.addLayout(est_col, 1, 1)

        # Recurrence
        rec_col = QVBoxLayout()
        rec_col.addWidget(QLabel("RECURRENCE"))
        self._recurrence_combo = QComboBox()
        self._recurrence_combo.addItems(["Does not repeat", "Daily", "Weekly", "Monthly"])
        self._recurrence_combo.currentTextChanged.connect(self._on_recurrence_changed)
        rec_col.addWidget(self._recurrence_combo)
        meta_grid.addLayout(rec_col, 2, 0)

        # Weekly pills
        self._weekly_widget = QWidget()
        weekly_layout = QHBoxLayout(self._weekly_widget)
        weekly_layout.setContentsMargins(0, 0, 0, 0)
        weekly_layout.setSpacing(4)
        self._day_pills: dict[str, QPushButton] = {}
        for day_code in ["SU", "MO", "TU", "WE", "TH", "FR", "SA"]:
            pill = QPushButton(day_code[0])
            pill.setCheckable(True)
            pill.setFixedSize(30, 30)
            pill.setProperty("day_code", day_code)
            pill.setStyleSheet("""
                QPushButton { background: #2A2D35; border: none; border-radius: 15px; color: #9CA3AF; font-weight: bold; }
                QPushButton:checked { background: #00E5FF; color: #000000; }
            """)
            weekly_layout.addWidget(pill)
            self._day_pills[day_code] = pill
        weekly_layout.addStretch()
        self._weekly_widget.hide()
        meta_grid.addWidget(self._weekly_widget, 2, 1)

        body_layout.addLayout(meta_grid)

        # ── 3. Description ───────────────────────────────────────────────
        body_layout.addWidget(section_label("DESCRIPTION"))
        self._desc_editor = QTextEdit()
        self._desc_editor.setPlaceholderText("Add notes, context, or links here…")
        self._desc_editor.setStyleSheet("""
            QTextEdit {
                background: #1A1A2A;
                border: 1px solid #2C2C36;
                border-radius: 8px;
                padding: 12px;
                color: #D0D0D0;
            }
        """)
        self._desc_editor.setMinimumHeight(100)
        body_layout.addWidget(self._desc_editor)

        # ── 4. Dependencies (blocked_by picker) ───────────────────────────
        body_layout.addWidget(section_label("DEPENDENCIES  (blocked by)"))

        dep_row = QHBoxLayout()
        self._dep_list = QListWidget()
        self._dep_list.setMaximumHeight(120)
        self._dep_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self._dep_list.customContextMenuRequested.connect(self._on_dep_context_menu)
        dep_row.addWidget(self._dep_list, stretch=1)

        dep_btns = QVBoxLayout()
        add_dep_btn = QPushButton("＋")
        add_dep_btn.setFixedSize(28, 28)
        add_dep_btn.setToolTip("Add a blocker task")
        add_dep_btn.setStyleSheet(
            "QPushButton { background: #1E2A1E; border: 1px solid #10B981; color: #10B981; "
            "border-radius: 6px; font-weight: bold; }"
            "QPushButton:hover { background: #10B981; color: #000; }"
        )
        add_dep_btn.clicked.connect(self._add_dependency)
        dep_btns.addWidget(add_dep_btn)

        rem_dep_btn = QPushButton("−")
        rem_dep_btn.setFixedSize(28, 28)
        rem_dep_btn.setToolTip("Remove selected blocker")
        rem_dep_btn.setStyleSheet(
            "QPushButton { background: #2A1010; border: 1px solid #EF4444; color: #EF4444; "
            "border-radius: 6px; font-weight: bold; }"
            "QPushButton:hover { background: #EF4444; color: #fff; }"
        )
        rem_dep_btn.clicked.connect(self._remove_dependency)
        dep_btns.addWidget(rem_dep_btn)
        dep_btns.addStretch()
        dep_row.addLayout(dep_btns)
        body_layout.addLayout(dep_row)

        # ── 5. Linked PARA Files ─────────────────────────────────────────
        files_hdr_row = QHBoxLayout()
        files_hdr_row.addWidget(section_label("LINKED RESOURCES"))
        files_hdr_row.addStretch()

        link_style = (
            "QPushButton { background: #2A2D35; border: none; color: #00E5FF; "
            "border-radius: 6px; padding: 4px 12px; font-size: 11px; font-weight: 600; }"
            "QPushButton:hover { background: #353942; }"
        )
        link_file_btn = QPushButton("📄 LINK FILE")
        link_file_btn.setStyleSheet(link_style)
        link_file_btn.clicked.connect(lambda: self._link_para_resource("file"))
        link_folder_btn = QPushButton("📁 LINK FOLDER")
        link_folder_btn.setStyleSheet(link_style)
        link_folder_btn.clicked.connect(lambda: self._link_para_resource("folder"))
        files_hdr_row.addWidget(link_file_btn)
        files_hdr_row.addWidget(link_folder_btn)
        body_layout.addLayout(files_hdr_row)

        self._files_container = QWidget()
        self._files_layout = QVBoxLayout(self._files_container)
        self._files_layout.setContentsMargins(0, 0, 0, 0)
        self._files_layout.setSpacing(6)
        body_layout.addWidget(self._files_container)

        # ── 6. Bottom action bar ─────────────────────────────────────────
        btn_bar = QFrame()
        btn_bar.setStyleSheet("QFrame { border-top: 1px solid #2C2C36; background: #111118; }")
        btn_bar.setFixedHeight(60)
        btn_layout = QHBoxLayout(btn_bar)
        btn_layout.setContentsMargins(16, 0, 16, 0)
        btn_layout.setSpacing(8)

        if self._current_task:
            delete_btn = QPushButton("🗑  Delete")
            delete_btn.setStyleSheet(
                "QPushButton { background: #3A1010; border: 1px solid #EF4444; color: #EF4444; "
                "padding: 8px 16px; border-radius: 6px; font-weight: 600; }"
                "QPushButton:hover { background: #EF4444; color: #FFF; }"
            )
            delete_btn.clicked.connect(self._delete_task)

            chain_btn = QPushButton("▾")
            chain_btn.setFixedSize(28, 36)
            chain_btn.setToolTip("Chain Delete")
            chain_btn.setStyleSheet(
                "QPushButton { background: #3A1010; border: 1px solid #EF4444; color: #EF4444; "
                "border-radius: 6px; }"
                "QPushButton:hover { background: #EF4444; color: #FFF; }"
            )
            chain_btn.clicked.connect(self._show_chain_delete_menu)

            del_group = QHBoxLayout()
            del_group.setSpacing(2)
            del_group.addWidget(delete_btn)
            del_group.addWidget(chain_btn)
            btn_layout.addLayout(del_group)

        btn_layout.addStretch()

        cancel_btn = QPushButton("CANCEL")
        cancel_btn.setStyleSheet(
            "QPushButton { background: transparent; border: 1px solid #2C2C36; color: #FFF; "
            "padding: 8px 24px; border-radius: 6px; font-weight: 600; }"
            "QPushButton:hover { background: #2C2C36; }"
        )
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Save Task")
        save_btn.setDefault(True)
        save_btn.setStyleSheet(
            "QPushButton { background: #00E5FF; border: none; border-radius: 6px; "
            "color: #000; font-weight: 800; padding: 8px 32px; }"
            "QPushButton:hover { background: #00F0FF; }"
        )
        save_btn.clicked.connect(self._save_changes)

        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        root.addWidget(btn_bar)

        self._populate(prefill_date)

    # ------------------------------------------------------------------
    # Recurrence helpers
    # ------------------------------------------------------------------

    def _on_recurrence_changed(self, text: str):
        self._weekly_widget.setVisible(text == "Weekly")

    def _get_rrule_string(self) -> str | None:
        rec = self._recurrence_combo.currentText()
        if rec == "Daily":
            return "RRULE:FREQ=DAILY"
        elif rec == "Weekly":
            checked = [k for k, v in self._day_pills.items() if v.isChecked()]
            byday = f";BYDAY={','.join(checked)}" if checked else ""
            return f"RRULE:FREQ=WEEKLY{byday}"
        elif rec == "Monthly":
            return "RRULE:FREQ=MONTHLY"
        return None

    def _parse_rrule_string(self, rrule: str):
        if not rrule:
            return
        if "FREQ=DAILY" in rrule:
            self._recurrence_combo.setCurrentText("Daily")
        elif "FREQ=MONTHLY" in rrule:
            self._recurrence_combo.setCurrentText("Monthly")
        elif "FREQ=WEEKLY" in rrule:
            self._recurrence_combo.setCurrentText("Weekly")
            m = re.search(r"BYDAY=([A-Z,]+)", rrule)
            if m:
                for day in m.group(1).split(","):
                    if day in self._day_pills:
                        self._day_pills[day].setChecked(True)

    # ------------------------------------------------------------------
    # Populate
    # ------------------------------------------------------------------

    def _populate(self, prefill_date):
        if self._current_task:
            t = self._current_task
            self._title_input.setPlainText(t.title)
            self._prio_combo.setCurrentText(t.priority.upper())
            self._status_combo.setCurrentText(t.status)
            self._desc_editor.setPlainText(t.description or "")
            self._est_spin.setValue(t.estimated_minutes or 0)

            if t.due_date:
                dt = t.due_date
                h = getattr(dt, "hour", 12)
                m = getattr(dt, "minute", 0)
                self._due_date_edit.setDateTime(QDateTime(dt.year, dt.month, dt.day, h, m, 0))
            else:
                self._due_date_edit.setDateTime(QDateTime(2000, 1, 1, 0, 0, 0))

            if getattr(t, "recurrence_rule", None):
                self._parse_rrule_string(t.recurrence_rule)

            # Linked files
            for lf in t.linked_files:
                self._add_file_row_path(lf.path)
            # Linked entities
            for le in t.linked_entities:
                self._add_entity_row(le)

            # Blocked-by deps
            self._refresh_dep_list()
        else:
            now = datetime.now()
            self._due_date_edit.setDateTime(QDateTime(now.year, now.month, now.day, 12, 0, 0))

        if prefill_date:
            old_time = self._due_date_edit.time()
            self._due_date_edit.setDateTime(
                QDateTime(prefill_date.year, prefill_date.month, prefill_date.day,
                          old_time.hour(), old_time.minute(), 0)
            )

    # ------------------------------------------------------------------
    # Dependency section
    # ------------------------------------------------------------------

    def _refresh_dep_list(self):
        self._dep_list.clear()
        if not self._current_task:
            return
        for blocker_id in self._current_task.blocked_by:
            blocker = self._tm.get_task(blocker_id)
            label = blocker.title if blocker else f"[Unknown: {blocker_id}]"
            item = QListWidgetItem(f"🔸 {label}")
            item.setData(Qt.UserRole, blocker_id)
            item.setForeground(QColor := __import__("PySide6.QtGui", fromlist=["QColor"]).QColor)
            item.setForeground(item.foreground())  # keep default; just storing data
            self._dep_list.addItem(item)

    def _add_dependency(self):
        """Open a picker dialog to select a blocking task."""
        all_tasks = self._tm.list_tasks()
        current_id = str(self._current_task.task_id) if self._current_task else None
        current_blocked_by = list(self._current_task.blocked_by) if self._current_task else []

        choices = [
            t for t in all_tasks
            if str(t.task_id) != current_id and str(t.task_id) not in current_blocked_by
        ]
        if not choices:
            QMessageBox.information(self, "No Tasks", "No other tasks available to add as blockers.")
            return

        labels = [f"{t.title} [{t.status}]" for t in choices]
        choice, ok = QInputDialog.getItem(
            self, "Add Blocker", "Select a task that blocks this one:", labels, 0, False
        )
        if ok and choice:
            idx = labels.index(choice)
            blocker_id = str(choices[idx].task_id)
            if self._current_task:
                self._current_task.blocked_by.append(blocker_id)
                self._refresh_dep_list()
            else:
                # Store for later
                if not hasattr(self, "_pending_deps"):
                    self._pending_deps = []
                self._pending_deps.append(blocker_id)
                item = QListWidgetItem(f"🔸 {choices[idx].title}")
                item.setData(Qt.UserRole, blocker_id)
                self._dep_list.addItem(item)

    def _remove_dependency(self):
        item = self._dep_list.currentItem()
        if not item:
            return
        blocker_id = item.data(Qt.UserRole)
        if self._current_task and blocker_id in self._current_task.blocked_by:
            self._current_task.blocked_by.remove(blocker_id)
            self._refresh_dep_list()
        elif hasattr(self, "_pending_deps") and blocker_id in self._pending_deps:
            self._pending_deps.remove(blocker_id)
            self._dep_list.takeItem(self._dep_list.row(item))

    def _on_dep_context_menu(self, pos: QPoint):
        item = self._dep_list.itemAt(pos)
        if not item:
            return
        menu = QMenu(self)
        menu.setStyleSheet("QMenu { background: #1A1A2A; color: #EF4444; border: 1px solid #EF4444; }")
        rm_act = menu.addAction("Remove Blocker")
        if menu.exec_(self._dep_list.mapToGlobal(pos)) == rm_act:
            self._remove_dependency()

    # ------------------------------------------------------------------
    # File / Entity linkage
    # ------------------------------------------------------------------

    def _add_file_row_path(self, path: str):
        row = QFrame()
        row.setStyleSheet("background: #11111A; border-radius: 6px; border: 1px solid #2C2C36;")
        rl = QHBoxLayout(row)
        rl.setContentsMargins(8, 4, 8, 4)
        name = os.path.basename(path)
        lbl = QLabel(name)
        lbl.setStyleSheet("color: #C0C0C0; font-size: 12px; border: none;")
        rl.addWidget(lbl, stretch=1)
        jump_btn = QPushButton("🔎")
        jump_btn.setFixedSize(24, 24)
        jump_btn.clicked.connect(
            lambda: self._bus.publish("task_highlight_file", {"path": path}) if self._bus else None
        )
        rl.addWidget(jump_btn)
        self._files_layout.addWidget(row)

    def _add_entity_row(self, entity):
        row = QFrame()
        row.setStyleSheet("background: #11111A; border-radius: 6px; border: 1px solid #2C2C36;")
        rl = QHBoxLayout(row)
        rl.setContentsMargins(8, 4, 8, 4)
        scheme = entity.scheme
        icon = {"para": "🗂", "yt": "▶️", "file": "📄"}.get(scheme, "🔗")
        lbl = QLabel(f"{icon}  {entity.display_label}")
        lbl.setStyleSheet("color: #C0C0C0; font-size: 12px; border: none;")
        rl.addWidget(lbl, stretch=1)
        open_btn = QPushButton("→")
        open_btn.setFixedSize(24, 24)
        if scheme == "para" and self._bus:
            # Convert para:// → absolute path
            path_part = entity.uri.replace("para://", "")
            from core.service_locator import ServiceLocator
            config = ServiceLocator().get("config")
            base = config.get("para.base_dir", "") if config else ""
            abs_path = os.path.join(base, path_part) if base else path_part
            open_btn.clicked.connect(
                lambda: self._bus.publish("task_highlight_file", {"path": abs_path})
            )
        elif scheme == "yt" and self._bus:
            open_btn.clicked.connect(
                lambda: self._bus.publish("task_highlight_video", {"uri": entity.uri})
            )
        rl.addWidget(open_btn)
        self._files_layout.addWidget(row)

    def _link_para_resource(self, mode="file"):
        from core.service_locator import ServiceLocator
        config = ServiceLocator().get("config")
        base_dir = config.get("para.base_dir", os.path.expanduser("~")) if config else os.path.expanduser("~")
        if not os.path.isdir(base_dir):
            base_dir = os.path.expanduser("~")

        if mode == "folder":
            path = QFileDialog.getExistingDirectory(self, "Link PARA Folder", base_dir)
        else:
            path, _ = QFileDialog.getOpenFileName(self, "Link PARA File", base_dir, "All Files (*)")

        if not path:
            return

        path = os.path.normpath(path)
        base_dir = os.path.normpath(base_dir)

        from pathlib import Path as PyPath
        try:
            is_within = PyPath(path).is_relative_to(PyPath(base_dir))
        except AttributeError:
            is_within = os.path.commonpath([path, base_dir]) == base_dir

        if not is_within:
            QMessageBox.critical(
                self, "Access Denied",
                f"Selected path is outside your PARA workspace.\n\nAllowed: {base_dir}\nSelected: {path}"
            )
            return

        if self._current_task:
            from apps.tasks.controllers.file_linker import FileLinker
            linker = FileLinker(self._tm, self._bus)
            if linker.link_file(self._current_task.task_id, path):
                self._current_task = self._tm.get_task(self._current_task.task_id)
                self._add_file_row_path(path)
            else:
                QMessageBox.warning(self, "Link Failed", "Could not link file (may already be linked).")
        else:
            # For new tasks, store pending
            if not hasattr(self, "_pending_files"):
                self._pending_files = []
            self._pending_files.append(path)
            self._add_file_row_path(path)

    # ------------------------------------------------------------------
    # Save
    # ------------------------------------------------------------------

    def _save_changes(self):
        title_text = self._title_input.toPlainText().strip()
        desc_text = self._desc_editor.toPlainText().strip()

        if not title_text:
            QMessageBox.warning(self, "Validation", "Title cannot be empty.")
            return

        combined = title_text + " " + desc_text
        calculated_tags = list(set(re.findall(r"[@#]\w+", combined)))

        if not calculated_tags:
            msgBox = QMessageBox(self)
            msgBox.setWindowTitle("Missing Context Tags")
            msgBox.setText(
                "Professional GTD tracking recommends at least one @context or #topic tag."
            )
            btn_back = msgBox.addButton("Go Back", QMessageBox.RejectRole)
            btn_anyway = msgBox.addButton("Save Anyway", QMessageBox.AcceptRole)
            msgBox.exec()
            if msgBox.clickedButton() == btn_back:
                return

        chosen_dt = self._due_date_edit.dateTime()
        d_val = None
        if chosen_dt.date().year() != 2000:
            d_val = datetime(
                chosen_dt.date().year(), chosen_dt.date().month(), chosen_dt.date().day(),
                chosen_dt.time().hour(), chosen_dt.time().minute(),
            )

        recurrence_rrule = self._get_rrule_string()
        est_mins = self._est_spin.value()

        # Collect dep IDs from the list widget
        dep_ids = []
        for i in range(self._dep_list.count()):
            item = self._dep_list.item(i)
            if item:
                dep_ids.append(item.data(Qt.UserRole))

        if self._current_task:
            t = self._current_task
            t.tags = calculated_tags
            t.title = title_text
            t.description = desc_text
            t.priority = self._prio_combo.currentText().lower()
            t.status = self._status_combo.currentText()
            t.due_date = d_val
            t.recurrence_rule = recurrence_rrule
            t.estimated_minutes = est_mins
            t.blocked_by = dep_ids

            ok, err = self._tm.update_task(t)
            if not ok:
                QMessageBox.critical(self, "Circular Dependency Detected", err)
                return
            self.task_saved.emit(t)
        else:
            blocked_by = dep_ids + getattr(self, "_pending_deps", [])
            new_task = Task(
                title=title_text,
                description=desc_text,
                tags=calculated_tags,
                priority=self._prio_combo.currentText().lower(),
                status=self._status_combo.currentText(),
                due_date=d_val,
                recurrence_rule=recurrence_rrule,
                estimated_minutes=est_mins,
                blocked_by=blocked_by,
            )
            self._tm.create_task(new_task)
            # Link any pending files
            for path in getattr(self, "_pending_files", []):
                self._tm.add_linked_file(str(new_task.task_id), path)
            self.task_saved.emit(new_task)

        self.accept()

    # ------------------------------------------------------------------
    # Deletion
    # ------------------------------------------------------------------

    def _delete_task(self):
        if not self._current_task:
            return
        reply = QMessageBox.question(
            self, "Confirm Delete",
            f"Delete '{self._current_task.title}'?\n\nThis will also unblock any tasks waiting on it.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self._tm.delete_task(self._current_task.task_id)
            self.reject()

    def _show_chain_delete_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #1A1A2A; color: #EF4444; border: 1px solid #EF4444; }"
            "QMenu::item:selected { background: #EF4444; color: #FFF; }"
        )
        act = menu.addAction("🔗 Delete Task Chain")
        act.triggered.connect(self._chain_delete_task)
        btn = self.sender()
        if btn:
            menu.exec_(btn.mapToGlobal(btn.rect().bottomLeft()))
        else:
            menu.exec_(self.cursor().pos())

    def _chain_delete_task(self):
        if not self._current_task:
            return
        reply = QMessageBox.question(
            self, "Confirm Chain Delete",
            f"Delete '{self._current_task.title}' AND all downstream tasks?\n\nThis cannot be undone.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            count = self._tm.chain_delete_task(self._current_task.task_id)
            if self._bus:
                try:
                    self._bus.publish("status_message", {
                        "message": f"Deleted {count} task(s) in chain.", "timeout": 4000
                    })
                except Exception:
                    pass
            self.reject()
