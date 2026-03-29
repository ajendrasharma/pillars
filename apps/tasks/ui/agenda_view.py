from __future__ import annotations

import logging
from datetime import datetime, timedelta

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QScrollArea, QLabel, QFrame
)
from PySide6.QtCore import Qt, Signal

from apps.tasks.models.task_model import Task
from apps.tasks.controllers.task_manager import TaskManager
from apps.tasks.ui.kanban_board import TaskCard

logger = logging.getLogger("pillars.tasks.agenda_view")


class AgendaView(QWidget):
    """Chronological timeline view for active tasks."""
    
    task_edit_requested = Signal(str, str) # Added status arg to match KanbanBoard
    task_archived = Signal(str)

    def __init__(self, task_manager: TaskManager, parent=None):
        super().__init__(parent)
        self._tm = task_manager
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        
        # We need a separate inner widget to hold the centered content
        self.content_widget = QWidget()
        self.content_widget.setStyleSheet("background: transparent;")
        
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.content_layout.setContentsMargins(24, 24, 24, 24)
        self.content_layout.setSpacing(12)
        
        self.scroll_area.setWidget(self.content_widget)
        layout.addWidget(self.scroll_area)

    def _on_task_archived(self, task_id: str):
        task = self._tm.get_task(task_id)
        if task:
            task.status = "archived"
            self._tm.update_task(task)
            self.refresh()

    def refresh(self, filter_text: str = "", sort_by_date: bool = False):
        logger.debug("AgendaView: re-rendering timeline blocks (filter=%r).", filter_text)
        # Clear existing layout
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                # We shouldn't have nested layouts, but just in case
                while item.layout().count():
                    child = item.layout().takeAt(0)
                    if child.widget():
                        child.widget().deleteLater()

        # Get all tasks by iterating through projects as requested
        tasks = []
        for proj in self._tm.all_projects:
            for t in proj.tasks:
                if t.status not in ("done", "archived"):
                    tasks.append(t)
        
        if filter_text:
            f = filter_text.lower()
            tasks = [t for t in tasks if f in t.title.lower() or any(f in tag.lower() for tag in t.tags)]
            
        today = datetime.now().date()
        next_7_days = today + timedelta(days=7)
        now = datetime.now()
        
        # Time groups config
        groups = {
            "OVERDUE": {"tasks": [], "color": "#EF4444"},
            "TODAY": {"tasks": [], "color": "#F59E0B"},
            "NEXT 7 DAYS": {"tasks": [], "color": "#3B82F6"},
            "UPCOMING / LATER": {"tasks": [], "color": "#6B7280"}
        }
        
        # Categorize tasks - safely normalize datetimes to naive for comparison
        for t in tasks:
            if not t.due_date:
                groups["UPCOMING / LATER"]["tasks"].append(t)
            else:
                try:
                    # Normalize: strip timezone info if present to compare against naive `now`
                    td = t.due_date
                    if hasattr(td, "tzinfo") and td.tzinfo is not None:
                        td = td.replace(tzinfo=None)
                    # Normalize: compare exclusively as date objects to avoid TypeError vs datetime.now()
                    td_date = td.date() if hasattr(td, "date") else td
                    now_date = now.date()
                    
                    if td_date < now_date:
                        groups["OVERDUE"]["tasks"].append(t)
                    elif td_date == now_date:
                        groups["TODAY"]["tasks"].append(t)
                    elif td_date <= (now_date + timedelta(days=7)):
                        groups["NEXT 7 DAYS"]["tasks"].append(t)
                    else:
                        groups["UPCOMING / LATER"]["tasks"].append(t)
                except Exception as e:
                    logger.warning(
                        "AgendaView: date parse error for task '%s' (due_date=%r): %s",
                        t.title, t.due_date, e,
                    )
                    groups["UPCOMING / LATER"]["tasks"].append(t)
                    
        # Render groups
        for title, info in groups.items():
            # Sort chronologically within bucket - normalize for sort key too
            def _sort_key(t):
                if not t.due_date:
                    return datetime.max
                try:
                    td = t.due_date
                    if hasattr(td, "tzinfo") and td.tzinfo is not None:
                        td = td.replace(tzinfo=None)
                    return td
                except Exception:
                    return datetime.max
            info["tasks"].sort(key=_sort_key)
            
            if not info["tasks"]:
                continue
                
            # Create the block container
            block = QFrame()
            block.setAttribute(Qt.WA_StyledBackground, True)
            block.setObjectName("TimelineBlock")
            block.setStyleSheet("""
                QFrame#TimelineBlock {
                    background-color: #1E1E24;
                    border-radius: 8px;
                    margin-bottom: 24px;
                }
            """)
            block.setMaximumWidth(800)
            
            block_layout = QVBoxLayout(block)
            block_layout.setContentsMargins(16, 16, 16, 16)
            block_layout.setSpacing(12)
            
            # Header
            title_text = title
            if title == "TODAY":
                total_mins = sum(getattr(t, "estimated_minutes", 0) for t in info["tasks"])
                if total_mins > 0:
                    title_text = f"TODAY ({total_mins} mins)"
                    
            header = QLabel(title_text)
            color = info["color"]
            header.setStyleSheet(f"""
                QLabel {{
                    color: {color};
                    font-size: 12pt;
                    font-weight: bold;
                    letter-spacing: 1.5px;
                    border-left: 3px solid {color};
                    padding-left: 8px;
                    margin-bottom: 12px;
                    background: transparent;
                }}
            """)
            block_layout.addWidget(header)
            
            for task in info["tasks"]:
                card = TaskCard(task, is_blocked=self._tm.is_task_blocked(task))
                # Ensure the card scales inside the block but maintains minimum bounds
                card.setMinimumWidth(300)
                
                # Setup signals identically to Kanban
                card.archive_requested.connect(self._on_task_archived)
                card.edit_requested.connect(lambda tid: self.task_edit_requested.emit(tid, ""))
                block_layout.addWidget(card)
                
            self.content_layout.addWidget(block)
                
        self.content_layout.addStretch()
