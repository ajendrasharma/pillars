import os
from PySide6.QtWidgets import QWidget, QHBoxLayout
from core.base_app import BaseApp
from apps.para.ui.para_dashboard import ParaDashboard
from apps.para.models.para_config_model import ParaConfig


class PARAApp(BaseApp):
    def __init__(self):
        super().__init__()
        self._main_view = None
        self._config = None

    @property
    def app_id(self) -> str: return "para_explorer"
    @property
    def app_name(self) -> str: return "PARA File Manager"
    @property
    def app_icon_path(self) -> str:
        # Custom PARA icon
        return os.path.join(os.getcwd(), "assets", "para_icon.png")

    def initialize(self, service_locator):
        self.service_locator = service_locator
        self.event_bus = service_locator.get("bus")
        config_manager = service_locator.get("config")
        
        # Subscribe to global configuration updates
        if self.event_bus:
            self.event_bus.subscribe("config_updated", self._on_config_updated)
        
        # Determine base directory for PARA from config or default
        base_dir = config_manager.get("para.base_dir", os.path.join(os.path.expanduser("~"), "PILLARS_PARA"))
        
        # Initialize Config mapped directly to settings.json
        self._config = ParaConfig(
            projects_path=config_manager.get("para.projects_path", os.path.join(base_dir, "Projects")),
            areas_path=config_manager.get("para.areas_path", os.path.join(base_dir, "Areas")),
            resources_path=config_manager.get("para.resources_path", os.path.join(base_dir, "Resources")),
            archives_path=config_manager.get("para.archives_path", os.path.join(base_dir, "Archives")),
            inbox_path=config_manager.get("para.inbox_path", os.path.join(base_dir, "Inbox")),
            downloads_path=config_manager.get("para.downloads_path", os.path.join(base_dir, "Downloads")),
            base_dir=base_dir
        )

    def get_main_view(self) -> QWidget:
        if self._main_view is None:
            self._main_view = ParaDashboard(self.service_locator, self._config)
        return self._main_view

    def cleanup(self):
        if self._main_view:
            self._main_view.cleanup()

    def get_app_toolbar(self) -> QWidget | None:
        return None  # All configuration is now central

    def _on_config_updated(self, settings: dict):
        """React to global configuration changes."""
        # Update config model
        base_dir = settings.get("para.base_dir", self._config.base_dir)
        self._config.projects_path = settings.get("para.projects_path", self._config.projects_path)
        self._config.areas_path = settings.get("para.areas_path", self._config.areas_path)
        self._config.resources_path = settings.get("para.resources_path", self._config.resources_path)
        self._config.archives_path = settings.get("para.archives_path", self._config.archives_path)
        self._config.inbox_path = settings.get("para.inbox_path", self._config.inbox_path)
        self._config.downloads_path = settings.get("para.downloads_path", self._config.downloads_path)
        self._config.base_dir = base_dir
        
        # Trigger refresh in UI if active
        if self._main_view:
            self._main_view.refresh_all_pillars()
