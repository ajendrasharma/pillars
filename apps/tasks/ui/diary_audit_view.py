"""
DiaryAuditView
==============
A read-only chronological ledger of all task lifecycle events recorded in
``diary.jsonl``.  Groups entries by calendar day and shows action, title,
and timestamp for each entry.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QPushButton
)
from PySide6.QtCore import Qt

from apps.tasks.controllers.task_manager import TaskManager


_ACTION_COLOR = {
    "create": "#10B981",   # emerald
    "update": "#3B82F6",   # blue
    "delete": "#EF4444",   # red
}
_ACTION_ICON = {
    "create": "✨",
    "update": "✏️",
    "delete": "🗑",
}


class DiaryAuditView(QWidget):
    """Read-only audit ledger reading from ``diary.jsonl``."""

    def __init__(self, task_manager: TaskManager, parent=None):
        super().__init__(parent)
        self._tm = task_manager

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header bar ────────────────────────────────────────────────────
        header = QFrame()
        header.setObjectName("DiaryHeader")
        header.setStyleSheet(
            "QFrame#DiaryHeader { background: #111118; border-bottom: 1px solid #2C2C36; }"
        )
        header.setFixedHeight(52)
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(20, 0, 20, 0)

        title_lbl = QLabel("📖  TASK AUDIT DIARY")
        title_lbl.setStyleSheet(
            "color: #00E5FF; font-weight: 800; font-size: 11px; letter-spacing: 2px;"
        )
        h_layout.addWidget(title_lbl)
        h_layout.addStretch()

        self._refresh_btn = QPushButton("⟳  Refresh")
        self._refresh_btn.setStyleSheet(
            "QPushButton { background: #1E1E2A; border: 1px solid #2C2C36; "
            "color: #9CA3AF; border-radius: 6px; padding: 4px 12px; font-size: 11px; }"
            "QPushButton:hover { border-color: #00E5FF; color: #00E5FF; }"
        )
        self._refresh_btn.clicked.connect(self.refresh)
        h_layout.addWidget(self._refresh_btn)
        root.addWidget(header)

        # ── Scrollable body ───────────────────────────────────────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        self._body = QWidget()
        self._body.setStyleSheet("background: transparent;")
        self._body_layout = QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(24, 20, 24, 20)
        self._body_layout.setSpacing(0)
        self._body_layout.setAlignment(Qt.AlignTop)

        scroll.setWidget(self._body)
        root.addWidget(scroll, stretch=1)

        self.refresh()

    # ------------------------------------------------------------------

    def refresh(self):
        # Clear
        while self._body_layout.count():
            item = self._body_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        diary_path = self._tm.diary_path
        if not diary_path.exists():
            lbl = QLabel("No diary entries yet.\nTask actions will appear here as you work.")
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet("color: #6B7280; font-size: 13px;")
            self._body_layout.addStretch()
            self._body_layout.addWidget(lbl)
            self._body_layout.addStretch()
            return

        # Parse entries
        entries = []
        try:
            for line in diary_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                entry = json.loads(line)
                ts = datetime.fromisoformat(entry["timestamp"])
                if ts.tzinfo:
                    ts = ts.astimezone(tz=None).replace(tzinfo=None)
                entries.append((ts, entry))
        except Exception as exc:
            lbl = QLabel(f"⚠️  Failed to read diary: {exc}")
            lbl.setStyleSheet("color: #EF4444;")
            self._body_layout.addWidget(lbl)
            return

        if not entries:
            lbl = QLabel("Diary is empty.")
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet("color: #6B7280;")
            self._body_layout.addStretch()
            self._body_layout.addWidget(lbl)
            self._body_layout.addStretch()
            return

        # Sort newest → oldest
        entries.sort(key=lambda x: x[0], reverse=True)

        # Group by date
        from itertools import groupby
        from datetime import date

        def _date_key(item):
            return item[0].date()

        for day_date, group in groupby(entries, key=_date_key):
            group_list = list(group)

            # Date header
            day_hdr = QLabel(day_date.strftime("%A, %B %d %Y").upper())
            day_hdr.setStyleSheet(
                "color: #4B5563; font-size: 10px; font-weight: 700; "
                "letter-spacing: 1.5px; margin-top: 20px; margin-bottom: 8px;"
            )
            self._body_layout.addWidget(day_hdr)

            # Separator
            sep = QFrame()
            sep.setFrameShape(QFrame.HLine)
            sep.setStyleSheet("color: #2C2C36;")
            sep.setFixedHeight(1)
            self._body_layout.addWidget(sep)

            for ts, entry in group_list:
                row = self._build_entry_row(ts, entry)
                self._body_layout.addWidget(row)

        self._body_layout.addStretch()

    def _build_entry_row(self, ts: datetime, entry: dict) -> QFrame:
        action = entry.get("action", "update").lower()
        task_data = entry.get("task", {})
        title = task_data.get("title", "Unknown Task")
        status = task_data.get("status", "")

        color = _ACTION_COLOR.get(action, "#9CA3AF")
        icon = _ACTION_ICON.get(action, "•")

        row = QFrame()
        row.setStyleSheet(
            f"QFrame {{ background: #111118; border-left: 3px solid {color}; "
            f"border-radius: 0 6px 6px 0; margin: 2px 0; }}"
        )

        rl = QHBoxLayout(row)
        rl.setContentsMargins(12, 8, 12, 8)
        rl.setSpacing(12)

        icon_lbl = QLabel(icon)
        icon_lbl.setFixedWidth(20)
        icon_lbl.setStyleSheet(f"color: {color}; font-size: 14px; background: transparent;")
        rl.addWidget(icon_lbl)

        action_lbl = QLabel(action.upper())
        action_lbl.setFixedWidth(56)
        action_lbl.setStyleSheet(
            f"color: {color}; font-size: 9px; font-weight: 700; "
            f"letter-spacing: 1px; background: transparent;"
        )
        rl.addWidget(action_lbl)

        title_lbl = QLabel(title)
        title_lbl.setStyleSheet("color: #E0E0E0; font-size: 12px; background: transparent;")
        title_lbl.setWordWrap(False)
        rl.addWidget(title_lbl, stretch=1)

        if status:
            st_lbl = QLabel(status.replace("_", " ").upper())
            st_lbl.setStyleSheet(
                "color: #6B7280; font-size: 10px; background: transparent;"
            )
            st_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            rl.addWidget(st_lbl)

        time_lbl = QLabel(ts.strftime("%H:%M"))
        time_lbl.setFixedWidth(40)
        time_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        time_lbl.setStyleSheet("color: #4B5563; font-size: 11px; background: transparent;")
        rl.addWidget(time_lbl)

        return row
