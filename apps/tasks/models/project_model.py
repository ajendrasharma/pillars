from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

class Project(BaseModel):
    """Pydantic model representing a project containing tasks.

    Attributes
    ----------
    id: UUID
        Unique identifier for the project.
    name: str
        Human‑readable name of the project.
    description: Optional[str]
        Optional longer description.
    created_at: datetime
        Timestamp when the project was created.
    task_ids: List[uuid.UUID]
        List of task identifiers belonging to this project.
    """

    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    name: str
    description: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    task_ids: List[uuid.UUID] = Field(default_factory=list)
