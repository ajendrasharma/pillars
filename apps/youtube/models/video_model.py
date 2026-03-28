from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, HttpUrl


class VideoMetadata(BaseModel):
    """Pydantic schema that mirrors the yt-dlp info dict for a single video.

    Only a curated, relevant subset of the full yt-dlp info dict is captured
    here; raw extra fields are silently ignored via ``model_config``.
    """

    model_config = {"extra": "ignore"}

    id: uuid.UUID = Field(default_factory=uuid.uuid4,
                          description="Internal identifier; unrelated to YouTube video ID.")
    youtube_id: str = Field(..., description="The YouTube video ID string (e.g. 'dQw4w9WgXcQ').")
    title: str
    uploader: Optional[str] = None
    channel_id: Optional[str] = None
    description: Optional[str] = None
    duration_seconds: Optional[int] = Field(None, alias="duration")
    view_count: Optional[int] = None
    like_count: Optional[int] = None
    upload_date: Optional[str] = Field(
        None,
        description="Upload date in YYYYMMDD format as returned by yt-dlp.",
    )
    webpage_url: Optional[str] = None
    thumbnail_url: Optional[str] = Field(None, alias="thumbnail")
    tags: List[str] = Field(default_factory=list)
    categories: List[str] = Field(default_factory=list)

    # Internal tracking fields (not from yt-dlp)
    category_label: str = Field(
        default="Uncategorised",
        description="User-assigned category inside the YouTube Hub.",
    )
    downloaded_at: datetime = Field(default_factory=datetime.utcnow)
    local_file_path: Optional[str] = Field(
        None,
        description="Absolute path to the downloaded media file, if any.",
    )
    transcribed: bool = False
