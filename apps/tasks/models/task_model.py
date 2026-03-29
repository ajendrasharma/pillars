from __future__ import annotations

from datetime import datetime, date
from typing import List, Optional, Literal
import uuid

from pydantic import BaseModel, Field

class LinkedFile(BaseModel):
    """Represents a file linked to a task.

    Attributes
    ----------
    id: UUID
        Unique identifier for the linked file.
    path: str
        Absolute path to the file on the filesystem.
    added_at: datetime
        Timestamp when the link was created.
    """

    file_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    path: str
    added_at: datetime = Field(default_factory=datetime.utcnow)

class ChecklistItem(BaseModel):
    item: str
    is_done: bool = False

class Task(BaseModel):
    """Pydantic model for a task.

    Attributes
    ----------
    id: UUID
        Unique identifier for the task.
    title: str
        Short title of the task.
    description: Optional[str]
        Detailed description.
    status: str
        Current status, e.g., "todo", "in_progress", "done".
    created_at: datetime
        Timestamp when the task was created.
    due_date: Optional[datetime]
        Optional deadline for the task.
    linked_files: List[LinkedFile]
        Files attached to the task.
    """

    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: Optional[str] = None
    status: Literal["in_line", "active", "on_hold", "done", "archived"] = Field(default="in_line")
    priority: Literal["high", "medium", "low", "none"] = Field(default="none")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    due_date: Optional[datetime] = None
    recurrence_rule: Optional[str] = None
    tags: List[str] = Field(default_factory=list, description="GTD tags: @context or #topic")
    history: list[dict] = Field(default_factory=list)
    linked_files: List[LinkedFile] = Field(default_factory=list)
    estimated_minutes: int = Field(default=0)
    blocked_by: List[str] = Field(default_factory=list, description="List of Task UUIDs that block this task")
    checklist: List[ChecklistItem] = Field(default_factory=list)

class Project(BaseModel):
    """Top-level wrapper mapping to a Task group graph/DAG."""
    project_name: Optional[str] = "Default Project"
    project_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    global_due_date: Optional[datetime] = None
    tasks: List[Task] = Field(default_factory=list)
