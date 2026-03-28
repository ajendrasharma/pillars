from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

class CalendarEvent(BaseModel):
    """Pydantic model representing a calendar event.

    Attributes
    ----------
    id: UUID
        Unique identifier for the event.
    title: str
        Title of the event.
    start: datetime
        Start datetime of the event.
    end: Optional[datetime]
        Optional end datetime; if omitted, event is considered instantaneous.
    description: Optional[str]
        Optional longer description.
    task_id: Optional[uuid.UUID]
        Optional reference to a Task this event is associated with.
    """

    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    title: str
    start: datetime
    end: Optional[datetime] = None
    description: Optional[str] = None
    task_id: Optional[uuid.UUID] = None
