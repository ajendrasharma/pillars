from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import List, Dict

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout,
    QFrame, QPushButton, QMenu, QApplication
)
from PySide6.QtCore import Qt, Signal, QMimeData, QPoint, QDate, QTimer
from PySide6.QtGui import QDrag, QMouseEvent

from apps.tasks.models.task_model import Task
from apps.tasks.controllers.task_manager import TaskManager


class DraggableTaskItem(QLabel):
    """A small label representing a Task inside a DayCell."""
    
    task_double_clicked = Signal(str)
    task_right_clicked = Signal(str, QPoint)
    task_selected = Signal(str)
    
    def __init__(self, task: Task, parent=None):
        super().__init__(parent)
        self.task_id = str(task.task_id)
        self.setText(task.title)
        self.setToolTip(f"<b>{task.title}</b><p>{task.description or ''}</p><i>(Double-click or Right-click to Edit)</i>")
        
        # Color based on priority
        bg = "#1a1a2a"
        border = "#2c2c36"
        if task.priority == "high": border = "#ff4444"
        elif task.priority == "medium": border = "#ffbb33"
        elif task.priority == "low": border = "#00C851"
        
        if task.status == "done":
            text_color = "#666"
            decoration = "text-decoration: line-through;"
        else:
            text_color = "#e0e0e0"
            decoration = ""
            
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet(f"""
            QLabel {{
                background: {bg};
                color: {text_color};
                border-left: 3px solid {border};
                border-radius: 3px;
                padding: 2px 4px;
                font-size: 10px;
                {decoration}
            }}
            QLabel:hover {{ 
                background: #2c2c36; 
                border: 1px solid #7000ff;
            }}
        """)
        self.setFixedHeight(22)
        
    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._drag_start_pos = event.pos()
            self.task_selected.emit(self.task_id)
        elif event.button() == Qt.RightButton:
            self.task_selected.emit(self.task_id)
            self.task_right_clicked.emit(self.task_id, event.globalPos())
        super().mousePressEvent(event)
            
    def mouseMoveEvent(self, event: QMouseEvent):
        if not (event.buttons() & Qt.LeftButton): return
        if (event.pos() - self._drag_start_pos).manhattanLength() < QApplication.startDragDistance():
            return
            
        drag = QDrag(self)
        mime = QMimeData()
        mime.setText(self.task_id)
        drag.setMimeData(mime)
        drag.exec_(Qt.MoveAction)
        
    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.task_double_clicked.emit(self.task_id)
        super().mouseDoubleClickEvent(event)


class DayCell(QFrame):
    """A single day in the calendar grid. Accepts dropped tasks."""
    
    date_double_clicked = Signal(date)
    date_right_clicked = Signal(date, QPoint)
    task_dropped = Signal(str, date)  # task_id, new_date
    date_selected = Signal(date)
    
    def __init__(self, day_date: date, current_month: int, parent=None):
        super().__init__(parent)
        self.day_date = day_date
        self.setObjectName("DayCell")
        self.setAcceptDrops(True)
        self._current_month = current_month
        
        is_current_month = (day_date.month == current_month)
        is_today = (day_date == date.today())
        
        bg_color = "#121220" if is_current_month else "#0a0a0f"
        border_color = "#00f0ff" if is_today else "#1f1f2e"
        
        self.setCursor(Qt.PointingHandCursor)
        
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(4, 4, 4, 4)
        self.layout.setSpacing(2)
        
        # Day Header
        self.lbl = QLabel(str(day_date.day))
        self.lbl.setAlignment(Qt.AlignRight | Qt.AlignTop)
        self.layout.addWidget(self.lbl)
        
        self.tasks_container = QWidget()
        self.tasks_container.setAttribute(Qt.WA_TransparentForMouseEvents, False) 
        self.tasks_layout = QVBoxLayout(self.tasks_container)
        self.tasks_layout.setContentsMargins(0, 0, 0, 0)
        self.tasks_layout.setSpacing(2)
        self.tasks_layout.setAlignment(Qt.AlignTop)
        
        self.layout.addWidget(self.tasks_container, stretch=1)
        self.update_style()
        
    def update_style(self, is_selected: bool = False):
        is_today = (self.day_date == date.today())
        is_current_month = (self.day_date.month == self._current_month)
        
        # Base colors
        bg_color = "#121220" if is_current_month else "#0a1015"
        text_col = "#ffffff" if is_today else ("#a0a0a0" if is_current_month else "#404040")
        
        # Highlight Logic
        if is_selected:
            border_color = "#00f0ff" # Bright Cyan for intent
            border_width = "2px"
            bg_color = "#1c2c3c"
        elif is_today:
            border_color = "#7000ff" # Faded Purple for "Now"
            border_width = "1px"
            bg_color = "#141428"
        else:
            border_color = "#1f1f2e"
            border_width = "1px"
            
        self.setStyleSheet(f"""
            #DayCell {{ 
                background: {bg_color}; 
                border: {border_width} solid {border_color};
                border-radius: 4px;
            }}
            #DayCell:hover {{ 
                border-color: #00f0ff; 
                background: #1c1c2c;
            }}
        """)
        self.lbl.setStyleSheet(f"color: {text_col}; font-size: 11px; font-weight: {'bold' if is_today else 'normal'}; border: none; background: transparent;")

    def add_task_widget(self, widget: DraggableTaskItem):
        self.tasks_layout.addWidget(widget)
        
    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()
            self.setStyleSheet("""DayCell { background: #1a2a3a; border: 1px dashed #00f0ff; }""")
            
    def dragLeaveEvent(self, event):
        is_today = (self.day_date == date.today())
        is_current_month = (self.day_date.month == self._current_month)
        bg = "#121220" if is_current_month else "#0a0a0f"
        border = "#00f0ff" if is_today else "#1f1f2e"
        b_w = "2px" if is_today else "1px"
        self.setStyleSheet(f"DayCell {{ background: {bg}; border: {b_w} solid {border}; }} DayCell:hover {{ background: #1a1a2a; border: 1px solid #7000ff; }}")
        
    def dropEvent(self, event):
        self.dragLeaveEvent(event)
        task_id = event.mimeData().text()
        if task_id:
            self.task_dropped.emit(task_id, self.day_date)
            event.acceptProposedAction()
            
    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.date_selected.emit(self.day_date)
        elif event.button() == Qt.RightButton:
            self.date_selected.emit(self.day_date)
            self.date_right_clicked.emit(self.day_date, event.globalPos())
        super().mousePressEvent(event)
        
    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.date_double_clicked.emit(self.day_date)
        super().mouseDoubleClickEvent(event)


class CalendarView(QWidget):
    """Google Calendar-style month grid view with draggable tasks."""
    
    date_selected = Signal(date)
    task_selected = Signal(object) # Task
    
    def __init__(self, task_manager: TaskManager, parent=None):
        super().__init__(parent)
        self._tm = task_manager
        self._current_date = date.today().replace(day=1)
        self._selected_date = date.today()
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Header Controls
        hdr_layout = QHBoxLayout()
        self.prev_btn = QPushButton("◀")
        self.prev_btn.setFixedSize(30, 30)
        self.prev_btn.clicked.connect(self._prev_month)
        
        self.next_btn = QPushButton("▶")
        self.next_btn.setFixedSize(30, 30)
        self.next_btn.clicked.connect(self._next_month)
        
        self.month_lbl = QLabel()
        self.month_lbl.setStyleSheet("color: #00f0ff; font-size: 18px; font-weight: bold;")
        self.month_lbl.setAlignment(Qt.AlignCenter)
        
        self.today_btn = QPushButton("Today")
        self.today_btn.clicked.connect(self._go_today)
        self.today_btn.setStyleSheet("""
            QPushButton { background: #1a1a2a; color: #fff; padding: 4px 12px; border: 1px solid #2c2c36; border-radius: 4px; }
            QPushButton:hover { background: #2c2c36; }
        """)
        
        hdr_layout.addWidget(self.prev_btn)
        hdr_layout.addWidget(self.month_lbl, stretch=1)
        hdr_layout.addWidget(self.today_btn)
        hdr_layout.addWidget(self.next_btn)
        layout.addLayout(hdr_layout)
        
        # Days of week header
        dow_layout = QHBoxLayout()
        dow_layout.setContentsMargins(0, 0, 0, 0)
        dow_layout.setSpacing(0)
        for day_name in ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]:
            lbl = QLabel(day_name)
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet("color: #888; font-size: 11px; font-weight: bold; padding: 4px;")
            dow_layout.addWidget(lbl)
        layout.addLayout(dow_layout)
        
        # Grid
        self.grid = QGridLayout()
        self.grid.setSpacing(0)
        self.grid.setContentsMargins(0, 0, 0, 0)
        
        grid_container = QWidget()
        grid_container.setLayout(self.grid)
        layout.addWidget(grid_container, stretch=1)
        
        self.refresh()
        
    def _prev_month(self):
        new_month = self._current_date.month - 1
        new_year = self._current_date.year
        if new_month == 0:
            new_month = 12
            new_year -= 1
        self._current_date = date(new_year, new_month, 1)
        self.refresh()
        
    def _next_month(self):
        new_month = self._current_date.month + 1
        new_year = self._current_date.year
        if new_month == 13:
            new_month = 1
            new_year += 1
        self._current_date = date(new_year, new_month, 1)
        self.refresh()
        
    def _go_today(self):
        self._current_date = date.today().replace(day=1)
        self._selected_date = date.today()
        self.date_selected.emit(self._selected_date)
        self.refresh()
        
    def refresh(self):
        self.month_lbl.setText(self._current_date.strftime("%B %Y"))
        
        # Determine if we even need to rebuild the grid (only if month changed)
        # We'll use a tag to see what's in the grid now
        grid_id = self._current_date.strftime("%Y-%m")
        current_grid_id = getattr(self, "_active_grid_id", None)
        
        # Clear/Rebuild only on month change
        if grid_id != current_grid_id:
            for i in reversed(range(self.grid.count())):
                w = self.grid.itemAt(i).widget()
                if w: w.setParent(None); w.deleteLater()
            
            self._active_grid_id = grid_id
            self._cell_widgets = {} # date -> DayCell
            
            first_day = date(self._current_date.year, self._current_date.month, 1)
            start_date = first_day - timedelta(days=(first_day.weekday() + 1) % 7)
            curr = start_date
            
            for row in range(6):
                for col in range(7):
                    cell = DayCell(curr, self._current_date.month)
                    cell.date_double_clicked.connect(self._on_date_double_clicked)
                    cell.date_selected.connect(self._on_date_single_selected)
                    cell.date_right_clicked.connect(self._on_date_right_clicked)
                    cell.task_dropped.connect(self._on_task_dropped)
                    self.grid.addWidget(cell, row, col)
                    self._cell_widgets[curr] = cell
                    curr += timedelta(days=1)

        # Always update task widgets and selection styles
        tasks = self._tm.list_tasks()
        tasks_by_date: Dict[date, List[Task]] = {}
        for t in tasks:
            if t.due_date and t.status != "archived":
                tasks_by_date.setdefault(t.due_date, []).append(t)

        for d, cell in self._cell_widgets.items():
            # Clear old task widgets from cell
            while cell.tasks_layout.count():
                item = cell.tasks_layout.takeAt(0)
                if item.widget(): item.widget().deleteLater()
            
            # Update background / selection highlight
            cell.update_style(is_selected=(d == self._selected_date))
            
            # Add current task widgets
            for t in tasks_by_date.get(d, []):
                tw = DraggableTaskItem(t)
                tw.task_double_clicked.connect(self._on_task_double_clicked)
                tw.task_right_clicked.connect(self._on_task_right_clicked)
                tw.task_selected.connect(self._on_task_single_selected)
                cell.add_task_widget(tw)
                
    def _on_date_right_clicked(self, chosen_date: date, global_pos: QPoint):
        menu = QMenu(self)
        menu.setStyleSheet("QMenu { background: #1a1a2a; color: #fff; border: 1px solid #2c2c36; } QMenu::item:selected { background: #00f0ff; color: #000; }")
        
        add_act = menu.addAction(f"➕ Add Task for {chosen_date.strftime('%b %d')}")
        menu.addSeparator()
        goto_act = menu.addAction("📅 Go to Today")
        
        action = menu.exec_(global_pos)
        if action == add_act:
            self._on_date_double_clicked(chosen_date)
        elif action == goto_act:
            self._go_today()
                
    def _on_task_dropped(self, task_id: str, new_date: date):
        task = self._tm.get_task(task_id)
        if task and task.due_date != new_date:
            task.due_date = new_date
            self._tm.update_task(task)
            QTimer.singleShot(10, self.refresh)
            
    def _on_date_double_clicked(self, chosen_date: date):
        from apps.tasks.ui.task_detail_dialog import TaskDetailDialog
        from core.service_locator import ServiceLocator
        bus = ServiceLocator().get("bus")
        dialog = TaskDetailDialog(self._tm, bus, prefill_date=chosen_date, parent=self.window())
        if dialog.exec():
            # Refresh if user creates a task
            self.window().findChild(QWidget, "TasksDashboard").refresh()
            
    def _on_task_double_clicked(self, task_id: str):
        task = self._tm.get_task(task_id)
        if task:
            from apps.tasks.ui.task_detail_dialog import TaskDetailDialog
            from core.service_locator import ServiceLocator
            bus = ServiceLocator().get("bus")
            dialog = TaskDetailDialog(self._tm, bus, task=task, parent=self.window())
            if dialog.exec():
                self.window().findChild(QWidget, "TasksDashboard").refresh()
                
    def _on_date_single_selected(self, chosen_date: date):
        self._selected_date = chosen_date
        self.date_selected.emit(chosen_date)
        # Redraw to update highlights
        self.refresh()

    def _on_task_single_selected(self, task_id: str):
        task = self._tm.get_task(task_id)
        if task:
            self._selected_date = task.due_date
            self.task_selected.emit(task)
            self.refresh()
            
    def _on_task_right_clicked(self, task_id: str, global_pos: QPoint):
        task = self._tm.get_task(task_id)
        if not task: return
        
        menu = QMenu(self)
        menu.setStyleSheet("QMenu { background: #1a1a2a; color: #fff; border: 1px solid #2c2c36; } QMenu::item:selected { background: #00f0ff; color: #000; }")
        
        edit_act = menu.addAction("✏️ Edit Task")
        
        done_act = None
        if task.status != "done":
            menu.addSeparator()
            done_act = menu.addAction("✅ Mark as Done")
            
        menu.addSeparator()
        stat_menu = menu.addMenu("🔄 Change Status...")
        for st in ["in_line", "active", "on_hold", "done"]:
            act = stat_menu.addAction(st.capitalize())
            act.triggered.connect(lambda checked=False, s=st: self._change_task_status(task, s))
            
        menu.addSeparator()
        del_act = menu.addAction("🗑️ Delete Task")
        
        action = menu.exec_(global_pos)
        if action == edit_act:
            self._on_task_double_clicked(task_id)
        elif done_act and action == done_act:
            self._change_task_status(task, "done")
        elif action == del_act:
            from PySide6.QtWidgets import QMessageBox
            if QMessageBox.question(self, "Confirm Delete", f"Are you sure you want to delete '{task.title}'?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
                self._tm.delete_task(task_id)
                dash = self.window().findChild(QWidget, "TasksDashboard")
                if dash: dash.refresh()
            
    def _change_task_status(self, task: Task, new_status: str):
        if task.status != new_status:
            task.status = new_status
            self._tm.update_task(task)
            self.window().findChild(QWidget, "TasksDashboard").refresh()
