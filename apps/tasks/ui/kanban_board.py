"""
KanbanBoard
===========
Categorical pipeline with drag-and-drop status transitions.
Revamp: adds a "BLOCKED" pseudo-lane at the far left that automatically
receives tasks with unresolved dependencies.
"""
from __future__ import annotations

import logging
from typing import List

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QListWidget, QListWidgetItem,
    QLabel, QPushButton, QFrame, QAbstractItemView, QSizePolicy, QMessageBox
)
from PySide6.QtCore import Qt, Signal, QTimer, QMimeData
from PySide6.QtGui import QDrag, QFont, QColor

from apps.tasks.models.task_model import Task
from apps.tasks.controllers.task_manager import TaskManager

logger = logging.getLogger("pillars.tasks.kanban_board")

_LANE_CONFIG = {
    "in_line": ("IN LINE",  "Lane_InLine"),
    "active":  ("ACTIVE",   "Lane_Active"),
    "on_hold": ("ON HOLD",  "Lane_OnHold"),
    "done":    ("DONE",     "Lane_Done"),
}


# ─────────────────────────────────────────────────────────────────────────────
# TaskCard
# ─────────────────────────────────────────────────────────────────────────────

class TaskCard(QFrame):
    archive_requested = Signal(str)
    edit_requested = Signal(str)

    def __init__(self, task: Task, is_blocked: bool = False, parent=None):
        super().__init__(parent)
        self.task = task
        self.setObjectName("TaskCard")
        self.setCursor(Qt.PointingHandCursor)
        self.setProperty("priority", task.priority.lower())
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.setAttribute(Qt.WA_StyledBackground, True)

        p_colors = {
            "high":   "#EF4444",
            "medium": "#F59E0B",
            "low":    "#3B82F6",
            "none":   "#6B7280",
        }
        b_color = p_colors.get(task.priority.lower(), "#6B7280")
        self.setStyleSheet(
            f"QFrame#TaskCard {{ background-color: #1a1a2e; border-radius: 8px; border: 1px solid {b_color}; }}"
        )
        self.style().unpolish(self)
        self.style().polish(self)

        from PySide6.QtWidgets import QGraphicsDropShadowEffect, QGraphicsOpacityEffect

        if is_blocked:
            effect = QGraphicsOpacityEffect(self)
            effect.setOpacity(0.45)
            self.setGraphicsEffect(effect)
        else:
            shadow = QGraphicsDropShadowEffect(self)
            shadow.setBlurRadius(15)
            shadow.setXOffset(0)
            shadow.setYOffset(4)
            shadow.setColor(QColor(0, 0, 0, 80))
            self.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # Priority / meta row
        p_row = QHBoxLayout()
        p_row.setContentsMargins(0, 0, 0, 0)

        p_badge = QLabel(task.priority.upper())
        p_badge.setObjectName("PriorityPill")
        p_badge.setProperty("priority", task.priority.lower())
        p_badge.style().unpolish(p_badge)
        p_badge.style().polish(p_badge)
        p_row.addWidget(p_badge)

        if is_blocked:
            lock_lbl = QLabel("🔒 BLOCKED")
            lock_lbl.setStyleSheet(
                "color: #EF4444; font-size: 10px; font-weight: bold; "
                "background: #EF444422; padding: 2px 6px; border-radius: 4px;"
            )
            p_row.addWidget(lock_lbl)

        p_row.addStretch()

        if task.status == "done":
            arch_btn = QPushButton("📦")
            arch_btn.setFixedSize(22, 22)
            arch_btn.setToolTip("Archive this task")
            arch_btn.clicked.connect(lambda: self.archive_requested.emit(str(task.task_id)))
            p_row.addWidget(arch_btn)

        if task.due_date:
            try:
                date_str = task.due_date.strftime("%Y-%m-%d")
            except Exception:
                date_str = str(task.due_date)
            due_lbl = QLabel(f"📅 {date_str}")
            due_lbl.setObjectName("SecondaryText")
            p_row.addWidget(due_lbl)

        if task.estimated_minutes:
            mins_lbl = QLabel(f"⏱ {task.estimated_minutes}m")
            mins_lbl.setObjectName("SecondaryText")
            p_row.addWidget(mins_lbl)

        layout.addLayout(p_row)

        # Title
        title_lbl = QLabel(task.title)
        title_lbl.setObjectName("TaskTitle")
        title_lbl.setWordWrap(True)
        if task.status == "done":
            title_lbl.setStyleSheet("text-decoration: line-through; opacity: 0.6;")
        layout.addWidget(title_lbl)

        # Tags
        if task.tags:
            t_row = QHBoxLayout()
            t_row.setSpacing(6)
            t_row.setContentsMargins(0, 0, 0, 0)
            for tag in task.tags:
                t_lbl = QLabel(tag)
                tag_color = "#00f0ff" if tag.startswith("@") else "#7000ff"
                t_lbl.setStyleSheet(
                    f"background: {tag_color}11; color: {tag_color}; border-radius: 4px; "
                    f"padding: 2px 6px; font-size: 10px; border: 1px solid {tag_color}44;"
                )
                t_row.addWidget(t_lbl)
            t_row.addStretch()
            layout.addLayout(t_row)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.edit_requested.emit(str(self.task.task_id))
            event.accept()


# ─────────────────────────────────────────────────────────────────────────────
# KanbanList (drag source / drop target)
# ─────────────────────────────────────────────────────────────────────────────

class KanbanList(QListWidget):
    task_dropped = Signal(str, str)

    def __init__(self, status_key: str, parent=None):
        super().__init__(parent)
        self.status_key = status_key
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setSpacing(16)
        self.setStyleSheet("""
            QListWidget { background: transparent; border: none; outline: none; }
            QListWidget::item { background: transparent; border: none; padding: 0; margin: 0; }
            QListWidget::item:selected { background: transparent; }
            QListWidget::item:hover { background: transparent; }
        """)

    def startDrag(self, supportedActions):
        item = self.currentItem()
        if not item:
            return
        task_id = item.data(Qt.UserRole)
        mime_data = QMimeData()
        mime_data.setData("application/x-task-id", task_id.encode("utf-8"))
        drag = QDrag(self)
        drag.setMimeData(mime_data)
        widget = self.itemWidget(item)
        if widget:
            drag.setPixmap(widget.grab())
        drag.exec_(Qt.CopyAction)

    def dragEnterEvent(self, event):
        event.accept() if event.mimeData().hasFormat("application/x-task-id") else super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        event.accept() if event.mimeData().hasFormat("application/x-task-id") else super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasFormat("application/x-task-id"):
            task_id = event.mimeData().data("application/x-task-id").data().decode("utf-8")
            self.task_dropped.emit(task_id, self.status_key)
            event.accept()


# ─────────────────────────────────────────────────────────────────────────────
# KanbanLane
# ─────────────────────────────────────────────────────────────────────────────

class KanbanLane(QFrame):
    task_moved = Signal(str, str)
    task_archived = Signal(str)
    task_edit_req = Signal(str, str)

    def __init__(self, key: str, parent=None):
        super().__init__(parent)
        self.status_key = key
        label, obj_name = _LANE_CONFIG.get(key, ("UNKNOWN", "Lane_Unknown"))
        self.setObjectName(obj_name)
        self.setMinimumWidth(240)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        hdr = QLabel(label)
        hdr.setObjectName("Heading")
        layout.addWidget(hdr)

        self._list = KanbanList(key)
        self._list.task_dropped.connect(self.task_moved.emit)
        layout.addWidget(self._list)

        add_btn = QPushButton("＋ Add New Action")
        add_btn.setObjectName("PrimaryButton")
        add_btn.clicked.connect(lambda: self.task_edit_req.emit("", self.status_key))
        layout.addWidget(add_btn)

    def add_task(self, task: Task, is_blocked: bool = False) -> None:
        item = QListWidgetItem(self._list)
        item.setData(Qt.UserRole, str(task.task_id))
        card = TaskCard(task, is_blocked=is_blocked)
        card.archive_requested.connect(self.task_archived.emit)
        card.edit_requested.connect(lambda tid: self.task_edit_req.emit(tid, self.status_key))
        item.setSizeHint(card.sizeHint())
        self._list.addItem(item)
        self._list.setItemWidget(item, card)


# ─────────────────────────────────────────────────────────────────────────────
# BlockedLane — read-only pseudo-lane
# ─────────────────────────────────────────────────────────────────────────────

class BlockedLane(QFrame):
    """Read-only lane showing tasks with unresolved dependencies."""
    task_edit_req = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Lane_Blocked")
        self.setMinimumWidth(200)
        self.setMaximumWidth(240)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        hdr = QLabel("🔒  BLOCKED")
        hdr.setStyleSheet(
            "color: #EF4444; font-size: 11px; font-weight: 800; letter-spacing: 1.5px;"
        )
        layout.addWidget(hdr)

        self._list = QListWidget()
        self._list.setSpacing(8)
        self._list.setStyleSheet("""
            QListWidget { background: transparent; border: none; outline: none; }
            QListWidget::item { background: transparent; border: none; }
        """)
        layout.addWidget(self._list)
        layout.addStretch()

    def clear(self):
        self._list.clear()

    def add_task(self, task: Task) -> None:
        item = QListWidgetItem(self._list)
        item.setData(Qt.UserRole, str(task.task_id))
        card = TaskCard(task, is_blocked=True)
        card.edit_requested.connect(lambda tid: self.task_edit_req.emit(tid, task.status))
        item.setSizeHint(card.sizeHint())
        self._list.addItem(item)
        self._list.setItemWidget(item, card)


# ─────────────────────────────────────────────────────────────────────────────
# KanbanBoard
# ─────────────────────────────────────────────────────────────────────────────

class KanbanBoard(QWidget):
    task_edit_requested = Signal(str, str)

    def __init__(self, task_manager: TaskManager, parent=None):
        super().__init__(parent)
        self._tm = task_manager

        root = QHBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Blocked pseudo-lane (leftmost)
        self.lane_blocked = BlockedLane()
        self.lane_blocked.task_edit_req.connect(self.task_edit_requested.emit)
        root.addWidget(self.lane_blocked)

        # Thin vertical separator
        sep = QFrame()
        sep.setFrameShape(QFrame.VLine)
        sep.setStyleSheet("color: #2C2C36;")
        sep.setFixedWidth(1)
        root.addWidget(sep)

        # Status lanes
        for status in _LANE_CONFIG:
            lane = KanbanLane(status)
            lane.task_moved.connect(self._on_task_moved)
            lane.task_archived.connect(self._on_task_archived)
            lane.task_edit_req.connect(self.task_edit_requested.emit)
            root.addWidget(lane)
            setattr(self, f"lane_{status}", lane)

        self.refresh()

    def refresh(self, filter_text: str = "", sort_by_date: bool = False):
        logger.debug("KanbanBoard: refresh (filter=%r, sort=%s).", filter_text, sort_by_date)

        for status in _LANE_CONFIG:
            getattr(self, f"lane_{status}")._list.clear()
        self.lane_blocked.clear()

        tasks = []
        for proj in self._tm.all_projects:
            for t in proj.tasks:
                if t.status != "archived":
                    tasks.append(t)

        if filter_text:
            f = filter_text.lower()
            tasks = [t for t in tasks if f in t.title.lower() or any(f in tag.lower() for tag in t.tags)]

        if sort_by_date:
            from datetime import datetime
            tasks.sort(key=lambda t: (t.due_date or datetime.max))

        for task in tasks:
            is_blocked = self._tm.is_task_blocked(task)
            if is_blocked:
                self.lane_blocked.add_task(task)
            else:
                lane = getattr(self, f"lane_{task.status}", None)
                if lane:
                    lane.add_task(task, is_blocked=False)

        logger.debug("KanbanBoard: rendered %d task(s).", len(tasks))

    def _on_task_moved(self, task_id: str, new_status: str) -> None:
        task = self._tm.get_task(task_id)
        if task and task.status != new_status:
            # Prevent dropping a blocked task into an active lane
            if self._tm.is_task_blocked(task) and new_status not in ("on_hold",):
                QMessageBox.warning(
                    self,
                    "Task is Blocked",
                    f"'{task.title}' still has incomplete prerequisites.\n"
                    "Complete the blocking tasks first.",
                )
                return
            task.status = new_status
            from datetime import datetime, timezone
            task.history.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "message": f"Moved to {new_status}",
            })
            self._tm.update_task(task)
            QTimer.singleShot(100, self.refresh)

    def _on_task_archived(self, task_id: str):
        task = self._tm.get_task(task_id)
        if task:
            task.status = "archived"
            self._tm.update_task(task)
            self.refresh()
