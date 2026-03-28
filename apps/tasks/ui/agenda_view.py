from __future__ import annotations

from datetime import datetime, timedelta

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QScrollArea, QLabel
)
from PySide6.QtCore import Qt, Signal

from apps.tasks.models.task_model import Task
from apps.tasks.controllers.task_manager import TaskManager
from apps.tasks.ui.kanban_board import TaskCard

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

        tasks = [t for t in self._tm.list_tasks() if t.status not in ("done", "archived")]
        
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
        
        # Categorize tasks
        for t in tasks:
            if not t.due_date:
                groups["UPCOMING / LATER"]["tasks"].append(t)
            else:
                if t.due_date < now:
                    groups["OVERDUE"]["tasks"].append(t)
                elif t.due_date.date() == now.date():
                    groups["TODAY"]["tasks"].append(t)
                elif t.due_date.date() <= (now.date() + timedelta(days=7)):
                    groups["NEXT 7 DAYS"]["tasks"].append(t)
                else:
                    groups["UPCOMING / LATER"]["tasks"].append(t)
                    
        # Render groups
        for title, info in groups.items():
            # Sort chronologically within bucket
            info["tasks"].sort(key=lambda t: t.due_date or datetime.max)
            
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
            header = QLabel(title)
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
                card = TaskCard(task)
                # Ensure the card scales inside the block but maintains minimum bounds
                card.setMinimumWidth(300)
                
                # Setup signals identically to Kanban
                card.archive_requested.connect(self._on_task_archived)
                card.edit_requested.connect(lambda tid: self.task_edit_requested.emit(tid, ""))
                block_layout.addWidget(card)
                
            self.content_layout.addWidget(block)
                
        self.content_layout.addStretch()
