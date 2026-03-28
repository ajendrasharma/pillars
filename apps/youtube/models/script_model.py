from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class ResearchScript(BaseModel):
    """Pydantic model for a YouTube research / content script document.

    Scripts are authored inside the Script Editor panel and saved to disk as
    Markdown files by :class:`~apps.youtube.script_manager.ScriptManager`.
    """

    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    title: str = Field(..., description="Script / document title.")
    body: str = Field(default="", description="Full Markdown body of the script.")

    # Optional link to source video(s)
    video_ids: List[uuid.UUID] = Field(
        default_factory=list,
        description="Internal VideoMetadata IDs this script references.",
    )
    youtube_urls: List[str] = Field(
        default_factory=list,
        description="Raw YouTube URLs used as research sources.",
    )
    tags: List[str] = Field(default_factory=list)

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    file_path: Optional[str] = Field(
        None,
        description="Absolute path to the persisted .md file on disk.",
    )
