from pydantic import BaseModel, Field
from typing import Dict, Optional

class ParaConfig(BaseModel):
    """
    Configuration model for the PARA app.
    All paths should be absolute.
    """
    projects_path: str = Field(..., description="Path to active projects.")
    areas_path: str = Field(..., description="Path to areas of responsibility.")
    resources_path: str = Field(..., description="Path to topics of interest.")
    archives_path: str = Field(..., description="Path to completed items.")
    inbox_path: str = Field(..., description="Path to incoming or unsorted items.")
    downloads_path: str = Field(default="", description="Path to downloads or temporary items.")
    base_dir: str = Field(default="", description="Base PARA workspace root.")
    
    # UI Preferences
    column_widths: Dict[str, int] = Field(
        default={
            "Projects": 250,
            "Areas": 250,
            "Resources": 250,
            "Archives": 250,
            "Inbox": 250
        },
        description="Desired widths for each pillar column."
    )
    theme_variance: Optional[str] = Field("standard", description="Specific UI theme variant.")

    class Config:
        populate_by_name = True
