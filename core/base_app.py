from abc import ABC, abstractmethod
from PySide6.QtWidgets import QWidget


class BaseApp(ABC):
    """
    Abstract interface that all plugin apps must implement.
    Each app is an independent QWidget that registers with the platform shell.
    """

    @property
    @abstractmethod
    def app_id(self) -> str:
        """A unique string identifier for the app (e.g., 'para_v1')."""
        pass

    @property
    @abstractmethod
    def app_name(self) -> str:
        """The display name for the app in the platform shell (e.g., 'PARA Explorer')."""
        pass

    @property
    @abstractmethod
    def app_icon_path(self) -> str:
        """The absolute path to the icon representing the app."""
        pass

    @abstractmethod
    def get_main_view(self) -> QWidget:
        """Return the main QWidget associated with the app."""
        pass

    @abstractmethod
    def initialize(self, service_locator):
        """Called once by the AppRegistry after registration."""
        pass

    @abstractmethod
    def cleanup(self):
        """Called by the platform when the app is being unloaded or closed."""
        pass

    def get_app_toolbar(self) -> QWidget | None:
        """
        Optional: Return a widget containing app-specific controls 
        to be displayed in the unified platform header.
        """
        return None
