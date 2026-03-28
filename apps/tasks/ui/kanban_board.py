from __future__ import annotations

from typing import List

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QListWidget, QListWidgetItem,
    QLabel, QPushButton, QInputDialog, QMessageBox, QFrame, QSplitter,
    QAbstractItemView,
)
from PySide6.QtCore import Qt, Signal, QTimer, QMimeData, QPoint
from PySide6.QtGui import QPixmap, QDrag, QFont

from apps.tasks.models.task_model import Task
from apps.tasks.controllers.task_manager import TaskManager


# ─────────────────────────────────────────────────────────────────────────────
# Kanban Lane configuration
# ─────────────────────────────────────────────────────────────────────────────

_LANE_CONFIG = {
    "in_line": ("IN LINE", "#6e40c9", "#1c1060"),  # Inbox / Someday
    "active":  ("ACTIVE", "#58a6ff", "#0d2040"),    # Next Actions
    "on_hold": ("ON HOLD", "#f0a500", "#2a1a00"),   # Waiting For
    "done":    ("DONE", "#00ff9d", "#002820"),      # Reference / Archive
}

class TaskCard(QFrame):
    """Custom widget for task display in Kanban list."""
    
    archive_requested = Signal(str)
    
    def __init__(self, task: Task, parent=None):
        super().__init__(parent)
        self.task = task
        self.setObjectName("TaskCard")
        self.setCursor(Qt.PointingHandCursor)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)
        
        # Priority / Meta row
        p_row = QHBoxLayout()
        priority_colors = {
            "high": "#ff4444",
            "medium": "#ffbb33",
            "low": "#00C851",
            "none": "#a0a0a0"
        }
        p_color = priority_colors.get(task.priority, "#a0a0a0")
        p_badge = QLabel(task.priority.upper())
        p_badge.setStyleSheet(f"""
            QLabel {{
                background: {p_color}22;
                color: {p_color};
                border: 1px solid {p_color}44;
                border-radius: 4px;
                padding: 1px 6px;
                font-size: 9px;
                font-weight: 700;
            }}
        """)
        p_row.addWidget(p_badge)
        p_row.addStretch()
        
        if task.status == "done":
            arch_btn = QPushButton("📦")
            arch_btn.setToolTip("Archive task (log into diary)")
            arch_btn.setFixedSize(22, 22)
            arch_btn.setStyleSheet("""
                QPushButton { background: #1a1a2a; border: 1px solid #2c2c36; border-radius: 4px; font-size: 10px; }
                QPushButton:hover { background: #2c2c36; border-color: #f0a500; }
            """)
            arch_btn.clicked.connect(lambda: self.archive_requested.emit(str(task.task_id)))
            p_row.addWidget(arch_btn)

        if task.due_date:
            due_lbl = QLabel(f"📅 {task.due_date}")
            due_lbl.setStyleSheet("color: #a0a0a0; font-size: 10px;")
            p_row.addWidget(due_lbl)
        layout.addLayout(p_row)
        
        # Title
        title_lbl = QLabel(task.title)
        title_lbl.setWordWrap(True)
        title_lbl.setStyleSheet(f"color: {'#666' if task.status == 'done' else '#e0e0e0'}; font-weight: 600; font-size: 13px; {'text-decoration: line-through;' if task.status == 'done' else ''}")
        layout.addWidget(title_lbl)
        
        # Tags row (@context, #topic)
        if task.tags:
            t_row = QHBoxLayout()
            t_row.setSpacing(4)
            for tag in task.tags:
                t_lbl = QLabel(tag)
                tag_color = "#00f0ff" if tag.startswith("@") else "#7000ff"
                t_lbl.setStyleSheet(f"""
                    QLabel {{
                        background: {tag_color}11;
                        color: {tag_color};
                        border-radius: 3px;
                        padding: 1px 4px;
                        font-size: 10px;
                    }}
                """)
                t_row.addWidget(t_lbl)
            t_row.addStretch()
            layout.addLayout(t_row)

class KanbanList(QListWidget):
    """Subclass of QListWidget to handle custom drag-drop for tasks."""
    task_dropped = Signal(str, str) # task_id, new_status

    def __init__(self, status_key: str, parent=None):
        super().__init__(parent)
        self.status_key = status_key
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setStyleSheet("""
            QListWidget { background: transparent; border: none; outline: none; }
            QListWidget::item { padding: 0; margin-bottom: 8px; border-radius: 8px; }
            QListWidget::item:selected { background: transparent; }
        """)

    def startDrag(self, supportedActions):
        item = self.currentItem()
        if not item: return
        
        task_id = item.data(Qt.UserRole)
        if not task_id: return

        mime_data = QMimeData()
        mime_data.setData("application/x-task-id", task_id.encode("utf-8"))
        
        drag = QDrag(self)
        drag.setMimeData(mime_data)
        
        widget = self.itemWidget(item)
        if widget:
            pixmap = widget.grab()
            drag.setPixmap(pixmap)
            # Center the pixmap on the cursor
            drag.setHotSpot(QPoint(pixmap.width() // 2, pixmap.height() // 2))

        # We'll use CopyAction internally for Drag and drop to prevent QListWidget 
        # from automatically deleting the source item prematurely.
        # We handle the 'Move' ourselves via status update + refresh.
        drag.exec_(Qt.CopyAction)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat("application/x-task-id"):
            event.accept()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat("application/x-task-id"):
            event.accept()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasFormat("application/x-task-id"):
            task_id_bytes = event.mimeData().data("application/x-task-id")
            task_id = task_id_bytes.data().decode("utf-8")
            print(f"[Kanban] Task {task_id} dropped into {self.status_key}")
            self.task_dropped.emit(task_id, self.status_key)
            event.accept()
        else:
            super().dropEvent(event)

class KanbanLane(QFrame):
    """A single vertical lane in the Kanban board containing task cards."""

    task_moved = Signal(str, str)   # task_id, new_status
    task_archived = Signal(str)     # task_id
    task_edit_req = Signal(str, str) # task_id, initial_status

    def __init__(self, key: str, parent=None):
        super().__init__(parent)
        self.status_key = key
        label, accent, bg = _LANE_CONFIG.get(key, ("UNKNOWN", "#ffffff", "#111"))

        self.setObjectName("KanbanLane")
        self.setStyleSheet(f"""
            #KanbanLane {{
                background: {bg}ee;
                border: 1px solid {accent}33;
                border-radius: 12px;
            }}
        """)
        self.setMinimumWidth(250)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # Lane header
        self._header_lbl = QLabel(label)
        self._header_lbl.setStyleSheet(
            f"color: {accent}; font-weight: 800; font-size: 12px; letter-spacing: 2px;"
        )
        layout.addWidget(self._header_lbl)

        # Task list
        self._list = KanbanList(key)
        self._list.task_dropped.connect(self.task_moved.emit)
        self._list.setContextMenuPolicy(Qt.CustomContextMenu)
        self._list.customContextMenuRequested.connect(self._on_context_menu)
        self._list.itemDoubleClicked.connect(self._on_item_double_clicked)
        layout.addWidget(self._list)

        # Add task button
        add_btn = QPushButton("＋ Add New Action")
        add_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px dashed {accent}44;
                border-radius: 8px;
                color: {accent}cc;
                font-size: 12px;
                padding: 8px;
            }}
            QPushButton:hover {{ background: {accent}11; color: {accent}; }}
        """)
        add_btn.clicked.connect(self._emit_add_request)
        layout.addWidget(add_btn)

    def add_task(self, task: Task) -> None:
        item = QListWidgetItem(self._list)
        item.setData(Qt.UserRole, str(task.task_id))
        
        card = TaskCard(task)
        card.archive_requested.connect(self.task_archived.emit)
        item.setSizeHint(card.sizeHint())
        self._list.addItem(item)
        self._list.setItemWidget(item, card)

    def _on_context_menu(self, pos):
        item = self._list.itemAt(pos)
        if not item: return
        
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        arch_act = menu.addAction("📦  Archive Task (log into diary)")
        arch_act.triggered.connect(lambda: self.task_archived.emit(item.data(Qt.UserRole)))
        menu.exec(self._list.viewport().mapToGlobal(pos))

    def _on_item_double_clicked(self, item):
        task_id = item.data(Qt.UserRole)
        if task_id:
            self.task_edit_req.emit(task_id, self.status_key)

    def _emit_add_request(self):
        # Notify dashboard to open add dialog with pre-filled status
        self.task_edit_req.emit("", self.status_key)

# ─────────────────────────────────────────────────────────────────────────────
# KanbanBoard
# ─────────────────────────────────────────────────────────────────────────────

_STATUSES = ["in_line", "active", "on_hold", "done"]

class KanbanBoard(QWidget):
    """4-lane Kanban board backed by a :class:`TaskManager`."""
    
    task_edit_requested = Signal(str, str) # task_id, initial_status

    def __init__(self, task_manager: TaskManager, parent=None):
        super().__init__(parent)
        self._tm = task_manager

        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        self._lanes: dict[str, KanbanLane] = {}
        for status in _STATUSES:
            lane = KanbanLane(status)
            lane.task_moved.connect(self._on_task_moved)
            lane.task_archived.connect(self._on_task_archived)
            lane.task_edit_req.connect(self.task_edit_requested.emit)
            self._lanes[status] = lane
            root.addWidget(lane)

        self.refresh()

    def refresh(self, filter_text: str = "", sort_by_date: bool = False):
        """Reload tasks into lanes with optional filtering and sorting."""
        for lane in self._lanes.values():
            lane._list.clear()
            
        tasks = [t for t in self._tm.list_tasks() if t.status != "archived"]
        print(f"[KanbanBoard] Refreshing. Total active tasks: {len(tasks)}")
        
        # Filter
        if filter_text:
            f = filter_text.lower()
            tasks = [t for t in tasks if f in t.title.lower() or any(f in tag.lower() for tag in t.tags)]
            
        # Sort
        if sort_by_date:
            from datetime import date
            tasks.sort(key=lambda t: t.due_date or date.max)
            
        for task in tasks:
            lane = self._lanes.get(task.status)
            if lane:
                lane.add_task(task)

    def _on_task_moved(self, task_id: str, new_status: str) -> None:
        task = self._tm.get_task(task_id)
        if task:
            old_status = task.status
            if old_status == new_status:
                return
                
            print(f"[KanbanBoard] Moving task {task_id} from {old_status} to {new_status}")
            task.status = new_status
            from datetime import datetime, timezone
            task.history.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "message": f"Moved from {old_status} to {new_status}"
            })
            success = self._tm.update_task(task)
            print(f"[KanbanBoard] Update success: {success}")
            
            # Defer refresh by 200ms to avoid drag-drop artifacts and let DB settle
            QTimer.singleShot(200, self.refresh)

    def _on_task_archived(self, task_id: str):
        task = self._tm.get_task(task_id)
        if task:
            task.status = "archived"
            self._tm.update_task(task)
            QTimer.singleShot(0, self.refresh)
