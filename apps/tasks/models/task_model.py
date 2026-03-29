from __future__ import annotations

from datetime import datetime, date
from typing import List, Optional, Literal
import uuid

from pydantic import BaseModel, Field


class LinkedFile(BaseModel):
    """Legacy linked-file model, kept for backward-compatible deserialization."""
    file_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    path: str
    added_at: datetime = Field(default_factory=datetime.utcnow)


class LinkedEntity(BaseModel):
    """A cross-app URI reference attached to a task.

    Supports three URI schemes:
    - ``file://``  — absolute local path (e.g. ``file:///C:/0IPARA/paper.pdf``)
    - ``para://``  — PARA-relative path (e.g. ``para://Resources/ML/paper.pdf``)
    - ``yt://``    — YouTube Hub video (e.g. ``yt://<video_id>``)
    """
    entity_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    uri: str
    label: str = ""
    added_at: datetime = Field(default_factory=datetime.utcnow)

    @property
    def scheme(self) -> str:
        return self.uri.split("://")[0] if "://" in self.uri else "file"

    @property
    def display_label(self) -> str:
        return self.label or self.uri


class ChecklistItem(BaseModel):
    item: str
    is_done: bool = False


class Task(BaseModel):
    """Pydantic model for an atomic unit of work inside a Project DAG."""

    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: Optional[str] = None

    # Stored status — "blocked" is a *computed* display state derived from blocked_by at runtime
    status: Literal["in_line", "active", "on_hold", "done", "archived"] = Field(default="in_line")
    priority: Literal["high", "medium", "low", "none"] = Field(default="none")

    created_at: datetime = Field(default_factory=datetime.utcnow)
    due_date: Optional[datetime] = None
    scheduled_date: Optional[datetime] = None
    recurrence_rule: Optional[str] = None

    tags: List[str] = Field(default_factory=list, description="GTD tags: @context or #topic")
    history: list[dict] = Field(default_factory=list)

    # File linkage — legacy (preserved for migration)
    linked_files: List[LinkedFile] = Field(default_factory=list)
    # Cross-app URI linkage — new canonical field
    linked_entities: List[LinkedEntity] = Field(default_factory=list)

    estimated_minutes: int = Field(default=0)
    blocked_by: List[str] = Field(
        default_factory=list,
        description="List of Task UUIDs that must be 'done' before this task is actionable.",
    )
    checklist: List[ChecklistItem] = Field(default_factory=list)


class Project(BaseModel):
    """Top-level container mapping to a Task group / DAG."""
    project_name: Optional[str] = "Default Project"
    project_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    global_due_date: Optional[datetime] = None
    tasks: List[Task] = Field(default_factory=list)
