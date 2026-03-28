from __future__ import annotations

import os

from PySide6.QtWidgets import QWidget, QHBoxLayout

from core.base_app import BaseApp
from apps.youtube.ui.youtube_hub import YouTubeHub


class YouTubeApp(BaseApp):
    """Phase 4 – YouTube Media Hub implementation of :class:`BaseApp`."""

    def __init__(self):
        super().__init__()
        self._main_view: YouTubeHub | None = None
        self.service_locator = None

    @property
    def app_id(self) -> str:
        return "youtube_hub"

    @property
    def app_name(self) -> str:
        return "YouTube Hub"

    @property
    def app_icon_path(self) -> str:
        return os.path.join(os.getcwd(), "assets", "youtube_icon.png")

    def initialize(self, service_locator) -> None:
        self.service_locator = service_locator
        # Subscribe to configuration updates
        bus = service_locator.get("bus")
        if bus:
            bus.subscribe("config_updated", self._on_config_updated)

    def get_main_view(self) -> QWidget:
        if self._main_view is None:
            self._main_view = YouTubeHub(self.service_locator)
        return self._main_view

    def cleanup(self) -> None:
        if self._main_view is not None:
            self._main_view.cleanup()

    def get_app_toolbar(self) -> QWidget | None:
        return None  # Managed centrally in NavRail

    def _on_config_updated(self, settings: dict):
        """Pass configuration updates to the main view."""
        if self._main_view:
            self._main_view.refresh_settings(settings)
