import sys
import os
import traceback
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import Qt

# Core logic
from core.service_locator import ServiceLocator
from core.event_bus import EventBus
from core.app_registry import AppRegistry
from core.config_manager import ConfigManager
from core.activity_logger import ActivityLogger
from themes.theme_manager import ThemeManager

# Core startup checks
from core.startup_checks import run_startup_checks

# UI Shell
from platform_ui.main_window import MainWindow


class PillarsPlatform:
    """
    Main Application class that bootstraps the platform services, 
    manages the event loop, and handles global shell level errors.
    """

    def __init__(self):
        # 1. Enable HiDPI scaling before QApplication is created
        # PySide6 handles this automatically on most systems, but we ensure consistency.
        os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"
        self.app = QApplication(sys.argv)
        # self.app.setAttribute(Qt.AA_EnableHighDpiScaling)  # Deprecated in Qt 6
        # self.app.setAttribute(Qt.AA_UseHighDpiPixmaps)     # Deprecated in Qt 6
        
        # Set Application Icon
        from PySide6.QtGui import QIcon
        icon_path = os.path.join(os.getcwd(), "assets", "app_icon.png")
        if os.path.exists(icon_path):
            self.app.setWindowIcon(QIcon(icon_path))
            
        # Taskbar Fix for Windows
        if os.name == 'nt':
            try:
                import ctypes
                myappid = 'pillars.platform.v0.1.0' # arbitrary string
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
            except Exception:
                pass

        # 2. Global Exception Hunter
        sys.excepthook = self._handle_exception

        # 3. Initialize Global Services
        self._setup_services()

        # 4. Run platform startup checks (PARA folders, task links, overdue)
        run_startup_checks(ServiceLocator())

        # 5. Create Main Shell
        self.main_window = MainWindow(ServiceLocator())
        self.main_window.show()

    def _setup_services(self):
        """Configure and register all core platform services (pub/sub, config, theme, registry)."""
        # Register EventBus
        event_bus = EventBus()
        ServiceLocator.register("bus", event_bus)

        # Register ConfigManager
        config_path = os.path.join(os.getcwd(), "config", "settings.json")
        config_manager = ConfigManager(config_path)
        config_manager.load()
        ServiceLocator.register("config", config_manager)

        # Register ActivityLogger
        log_path = os.path.join(os.getcwd(), "logs", "activity.jsonl")
        activity_logger = ActivityLogger(log_path)
        ServiceLocator.register("logger", activity_logger)

        # Register ThemeManager
        theme_dir = os.path.join(os.getcwd(), "themes")
        theme_manager = ThemeManager(theme_dir)
        theme_manager.load_theme(config_manager.get("platform.theme", "dark_neon"))
        theme_manager.apply_theme(self.app)
        ServiceLocator.register("theme", theme_manager)

        # Register AppRegistry and Discover plugins
        apps_dir = os.path.join(os.getcwd(), "apps")
        registry = AppRegistry(apps_dir)
        registry.discover_and_load(ServiceLocator())
        ServiceLocator.register("registry", registry)

    def _handle_exception(self, type, value, tb):
        """Global recovery mechanism for unhandled application-level crashes."""
        error_msg = "".join(traceback.format_exception(type, value, tb))
        print(f"CRITICAL PLATFORM ERROR:\n{error_msg}")
        
        # Display crash dialog to the user
        msg_box = QMessageBox()
        msg_box.setIcon(QMessageBox.Critical)
        msg_box.setWindowTitle("PILLARS - Runtime Error")
        msg_box.setText("An unexpected exception occurred in the platform core.")
        msg_box.setInformativeText(str(value))
        msg_box.setDetailedText(error_msg)
        msg_box.exec()
        
        # sys.exit(1) # In some cases, we might want to shut down. 
        # For a shell, maybe keep it alive unless it's a core crash.

    def run(self):
        """Invoke the Qt event loop."""
        return self.app.exec()


def main():
    """Main procedure."""
    platform = PillarsPlatform()
    sys.exit(platform.run())


if __name__ == "__main__":
    main()
