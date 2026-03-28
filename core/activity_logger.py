import os
import json
from datetime import datetime, timezone
from typing import Any, Dict

class ActivityLogger:
    """
    Centralised logging service for high-level user actions across the platform.
    Writes to a persistent JSONL or text file for audit and debugging purposes.
    """

    def __init__(self, log_path: str):
        self.log_path = log_path
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)

    def log_action(self, app_id: str, action: str, details: Dict[str, Any] = None):
        """
        Record a significant user-driven event.
        
        Parameters:
        -----------
        app_id: str
            Identifier of the app where the action occurred (e.g., 'tasks', 'youtube').
        action: str
            High-level description of the action (e.g., 'CREATE_TASK', 'CONVERT_FILE').
        details: dict, optional
            Key-value pairs with relevant context (e.g., task_id, filenames).
        """
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "app_id": app_id,
            "action": action,
            "details": details or {}
        }
        
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception as e:
            # Silent failure for logging to avoid crashing the main app
            print(f"[ActivityLogger] Failed to write log: {e}")

    def get_recent_logs(self, limit: int = 50):
        """Helper for debugging to read back logs."""
        if not os.path.exists(self.log_path):
            return []
        
        logs = []
        try:
            with open(self.log_path, "r", encoding="utf-8") as f:
                for line in f:
                    logs.append(json.loads(line))
            return logs[-limit:]
        except:
            return []
