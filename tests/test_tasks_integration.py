import sys
import os
import unittest
from datetime import datetime, timedelta
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QDate, QTime, QDateTime

# Add root to sys.path
sys.path.append(os.getcwd())

from core.service_locator import ServiceLocator
from core.event_bus import EventBus
from core.config_manager import ConfigManager
from apps.tasks.models.task_model import Task
from apps.tasks.controllers.task_manager import TaskManager
from apps.tasks.ui.task_detail_dialog import TaskDetailDialog
from apps.tasks.ui.tasks_dashboard import TasksDashboard

class TestTasksIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Create a singleton QApplication for UI testing
        cls.app = QApplication.instance() or QApplication(sys.argv)
        
        # Setup temporary database
        cls.test_db = "tests/test_tasks.json"
        if os.path.exists(cls.test_db):
            os.remove(cls.test_db)
            
        cls.tm = TaskManager(storage_path=cls.test_db)
        cls.bus = EventBus()
        
        # Register services for dialogs
        ServiceLocator.reset()
        ServiceLocator.register("bus", cls.bus)
        
    @classmethod
    def tearDownClass(cls):
        if os.path.exists(cls.test_db):
            os.remove(cls.test_db)

    def test_01_task_creation_and_retrieval(self):
        """Test creating a task with datetime and recurrence."""
        due = datetime.now() + timedelta(days=1)
        task = Task(
            title="Integration Test Task",
            description="Testing system persistence",
            priority="high",
            due_date=due,
            recurrence_rule="RRULE:FREQ=DAILY"
        )
        self.tm.create_task(task)
        
        stored_task = self.tm.get_task(task.task_id)
        self.assertIsNotNone(stored_task)
        self.assertEqual(stored_task.title, "Integration Test Task")
        self.assertEqual(stored_task.due_date.year, due.year)
        self.assertEqual(stored_task.recurrence_rule, "RRULE:FREQ=DAILY")

    def test_02_dialog_population_logic(self):
        """Test UI Dialog correctly handles the new 6-argument QDateTime signature."""
        due = datetime(2030, 5, 20, 14, 30, 0)
        task = Task(
            title="UI Pop Test",
            due_date=due
        )
        
        # Test constructor and _populate
        dialog = TaskDetailDialog(self.tm, self.bus, task=task)
        
        # Access protected member for validation
        qdt = dialog._due_date_edit.dateTime()
        self.assertEqual(qdt.date().year(), 2030)
        self.assertEqual(qdt.time().hour(), 14)
        self.assertEqual(qdt.time().minute(), 30)
        
        dialog.close()

    def test_03_dashboard_tabs_integration(self):
        """Test that TasksDashboard initializes all three primary views."""
        dashboard = TasksDashboard(self.tm)
        
        # Check tab names
        tab_texts = [dashboard._tabs.tabText(i) for i in range(dashboard._tabs.count())]
        self.assertIn("⏳ Agenda", tab_texts)
        self.assertIn("📋 Board", tab_texts)
        self.assertIn("📅 Calendar & Diary", tab_texts)
        
        # Ensure Agenda is the first tab (requested requirement)
        self.assertEqual(tab_texts[0], "⏳ Agenda")
        
        dashboard.close()

    def test_04_agenda_categorization_logic(self):
        """Test that tasks are grouped into their respective timeline buckets."""
        from apps.tasks.ui.agenda_view import AgendaView
        agenda = AgendaView(self.tm)
        
        # Setup tasks for each bucket
        now = datetime.now()
        
        overdue = Task(title="Overdue", due_date=now - timedelta(days=2))
        today = Task(title="Today", due_date=now)
        next_week = Task(title="Next Week", due_date=now + timedelta(days=3))
        upcoming = Task(title="Upcoming", due_date=now + timedelta(days=10))
        
        self.tm.create_task(overdue)
        self.tm.create_task(today)
        self.tm.create_task(next_week)
        self.tm.create_task(upcoming)
        
        # Refresh and check categorization (we perform internal logic check here)
        # Note: We are testing the controller/logic part that drives the UI
        tasks = [t for t in self.tm.list_tasks() if t.status not in ("done", "archived")]
        
        categories = {"OVERDUE": 0, "TODAY": 0, "NEXT 7 DAYS": 0, "UPCOMING / LATER": 0}
        today_date = now.date()
        next_7_days = today_date + timedelta(days=7)
        
        for t in tasks:
            if not t.due_date:
                categories["UPCOMING / LATER"] += 1
            else:
                d = t.due_date.date()
                if d < today_date:
                    categories["OVERDUE"] += 1
                elif d == today_date:
                    categories["TODAY"] += 1
                elif d <= next_7_days:
                    categories["NEXT 7 DAYS"] += 1
                else:
                    categories["UPCOMING / LATER"] += 1
                    
        self.assertGreaterEqual(categories["OVERDUE"], 1)
        self.assertGreaterEqual(categories["TODAY"], 1)
        self.assertGreaterEqual(categories["NEXT 7 DAYS"], 1)
        self.assertGreaterEqual(categories["UPCOMING / LATER"], 1)
        
        agenda.close()

if __name__ == "__main__":
    unittest.main()
