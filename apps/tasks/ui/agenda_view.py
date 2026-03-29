"""
AgendaView
==========
Chronological timeline of actionable tasks, grouped by urgency.
Features a real-time capacity banner warning when today's estimated workload
exceeds 480 minutes (8 hours).
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QLabel, QFrame, QPushButton
)
from PySide6.QtCore import Qt, Signal

from apps.tasks.models.task_model import Task
from apps.tasks.controllers.task_manager import TaskManager
from apps.tasks.ui.kanban_board import TaskCard

logger = logging.getLogger("pillars.tasks.agenda_view")

_CAPACITY_LIMIT_MINS = 480   # 8-hour workday


class _CapacityBanner(QFrame):
    """Banner shown on the Agenda header when today's estimated load is known."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("CapacityBanner")
        self.setFixedHeight(42)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(16, 0, 16, 0)
        self._layout.setSpacing(12)

        self._icon = QLabel("⚡")
        self._icon.setStyleSheet("font-size: 16px; background: transparent;")
        self._layout.addWidget(self._icon)

        self._msg = QLabel()
        self._msg.setStyleSheet("font-size: 11px; font-weight: 600; background: transparent;")
        self._layout.addWidget(self._msg, stretch=1)

        self._bar_widget = QFrame()
        self._bar_widget.setFixedSize(160, 8)
        self._bar_widget.setStyleSheet("border-radius: 4px; background: #2C2C36;")

        self._bar_fill = QFrame(self._bar_widget)
        self._bar_fill.setFixedHeight(8)
        self._bar_fill.move(0, 0)
        self._bar_fill.setStyleSheet("border-radius: 4px; background: #10B981;")
        self._layout.addWidget(self._bar_widget)

    def update_capacity(self, today_mins: int):
        pct = min(today_mins / _CAPACITY_LIMIT_MINS, 1.0)
        fill_w = int(pct * 160)
        self._bar_fill.setFixedWidth(max(fill_w, 4))

        hours = today_mins // 60
        mins = today_mins % 60
        human = f"{hours}h {mins}m" if hours else f"{mins}m"

        if today_mins > _CAPACITY_LIMIT_MINS:
            color = "#EF4444"
            warning = f"⚠️  OVER CAPACITY: {human} scheduled today (limit 8h)"
            self._bar_fill.setStyleSheet("border-radius: 4px; background: #EF4444;")
            self.setStyleSheet("QFrame#CapacityBanner { background: #1A0A0A; border-bottom: 1px solid #EF4444; }")
        elif today_mins > _CAPACITY_LIMIT_MINS * 0.8:
            color = "#F59E0B"
            warning = f"⚡ {human} today — nearing capacity"
            self._bar_fill.setStyleSheet("border-radius: 4px; background: #F59E0B;")
            self.setStyleSheet("QFrame#CapacityBanner { background: #12110A; border-bottom: 1px solid #F59E0B; }")
        else:
            color = "#10B981"
            warning = f"✓  {human} scheduled today" if today_mins else "Today's schedule is clear."
            self._bar_fill.setStyleSheet("border-radius: 4px; background: #10B981;")
            self.setStyleSheet("QFrame#CapacityBanner { background: #0A1210; border-bottom: 1px solid #10B981; }")

        self._msg.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {color}; background: transparent;")
        self._msg.setText(warning)


class AgendaView(QWidget):
    """Chronological timeline view for actionable (unblocked) tasks."""

    task_edit_requested = Signal(str, str)
    task_archived = Signal(str)

    def __init__(self, task_manager: TaskManager, parent=None):
        super().__init__(parent)
        self._tm = task_manager

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Capacity Banner
        self._capacity_banner = _CapacityBanner()
        root.addWidget(self._capacity_banner)

        # Scrollable content
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        self.content_widget = QWidget()
        self.content_widget.setStyleSheet("background: transparent;")
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.content_layout.setContentsMargins(24, 24, 24, 24)
        self.content_layout.setSpacing(12)

        self.scroll_area.setWidget(self.content_widget)
        root.addWidget(self.scroll_area, stretch=1)

    def _on_task_archived(self, task_id: str):
        task = self._tm.get_task(task_id)
        if task:
            task.status = "archived"
            self._tm.update_task(task)
            self.refresh()

    def refresh(self, filter_text: str = "", sort_by_date: bool = False):
        logger.debug("AgendaView: refresh (filter=%r).", filter_text)
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                while item.layout().count():
                    child = item.layout().takeAt(0)
                    if child.widget():
                        child.widget().deleteLater()

        # Only show actionable (unblocked) tasks
        tasks = []
        for proj in self._tm.all_projects:
            for t in proj.tasks:
                if t.status not in ("done", "archived") and not self._tm.is_task_blocked(t):
                    tasks.append(t)

        if filter_text:
            f = filter_text.lower()
            tasks = [t for t in tasks if f in t.title.lower() or any(f in tag.lower() for tag in t.tags)]

        now = datetime.now()

        groups = {
            "OVERDUE":         {"tasks": [], "color": "#EF4444"},
            "TODAY":           {"tasks": [], "color": "#F59E0B"},
            "NEXT 7 DAYS":     {"tasks": [], "color": "#3B82F6"},
            "UPCOMING / LATER":{"tasks": [], "color": "#6B7280"},
        }

        for t in tasks:
            if not t.due_date:
                groups["UPCOMING / LATER"]["tasks"].append(t)
                continue
            try:
                td = t.due_date
                if hasattr(td, "tzinfo") and td.tzinfo is not None:
                    td = td.replace(tzinfo=None)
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
                logger.warning("Date parse error for task '%s': %s", t.title, e)
                groups["UPCOMING / LATER"]["tasks"].append(t)

        # Update capacity banner from TODAY's tasks
        today_mins = sum(getattr(t, "estimated_minutes", 0) or 0 for t in groups["TODAY"]["tasks"])
        self._capacity_banner.update_capacity(today_mins)

        def _sort_key(t):
            if not t.due_date:
                return datetime.max
            try:
                td = t.due_date
                if hasattr(td, "tzinfo") and td.tzinfo is not None:
                    td = td.replace(tzinfo=None)
                return td if isinstance(td, datetime) else datetime.combine(td, datetime.min.time())
            except Exception:
                return datetime.max

        for title, info in groups.items():
            info["tasks"].sort(key=_sort_key)
            if not info["tasks"]:
                continue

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
            block.setMaximumWidth(820)

            block_layout = QVBoxLayout(block)
            block_layout.setContentsMargins(16, 16, 16, 16)
            block_layout.setSpacing(12)

            # Section header with task count and duration rollup
            total_mins = sum(getattr(t, "estimated_minutes", 0) or 0 for t in info["tasks"])
            dur_str = f"  •  {total_mins}m" if total_mins else ""
            header_text = f"{title}  ×{len(info['tasks'])}{dur_str}"

            header = QLabel(header_text)
            color = info["color"]
            header.setStyleSheet(f"""
                QLabel {{
                    color: {color};
                    font-size: 11pt;
                    font-weight: bold;
                    letter-spacing: 1.2px;
                    border-left: 3px solid {color};
                    padding-left: 8px;
                    margin-bottom: 8px;
                    background: transparent;
                }}
            """)
            block_layout.addWidget(header)

            for task in info["tasks"]:
                card = TaskCard(task, is_blocked=False)  # already filtered to unblocked
                card.setMinimumWidth(300)
                card.archive_requested.connect(self._on_task_archived)
                card.edit_requested.connect(lambda tid: self.task_edit_requested.emit(tid, ""))
                block_layout.addWidget(card)

            self.content_layout.addWidget(block)

        self.content_layout.addStretch()
