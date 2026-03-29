import sys
import os
import traceback

# ── Logging MUST be bootstrapped before any other platform import ────────────
from core.logging_config import setup_logging, get_logger
setup_logging()                          # initialises rotating file + stdout
logger = get_logger("main")
# ─────────────────────────────────────────────────────────────────────────────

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


def _build_crash_handler(app_logger):
    """Return a sys.excepthook that logs the traceback and shows a QMessageBox."""

    def _handle_exception(exc_type, exc_value, exc_tb):
        # Ignore KeyboardInterrupt so Ctrl-C in the terminal still works
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return

        full_traceback = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))

        # 1. Write to the rotating log as CRITICAL
        app_logger.critical(
            "Unhandled exception — application crash:\n%s", full_traceback
        )

        # 2. Show a user-facing crash dialog (only when QApplication is alive)
        if QApplication.instance():
            msg_box = QMessageBox()
            msg_box.setIcon(QMessageBox.Critical)
            msg_box.setWindowTitle("Application Crash — PILLARS")
            msg_box.setText(
                f"<b>An unhandled exception caused the application to crash.</b>"
                f"<br><br><code>{exc_type.__name__}: {exc_value}</code>"
            )
            msg_box.setInformativeText(
                "The full traceback has been written to <b>logs/pillars_app.log</b>.\n\n"
                "Expand 'Show Details' to view the traceback inline."
            )
            msg_box.setDetailedText(full_traceback)
            msg_box.exec()

        sys.exit(1)

    return _handle_exception


class PillarsPlatform:
    """
    Main Application class that bootstraps the platform services, 
    manages the event loop, and handles global shell level errors.
    """

    def __init__(self):
        logger.info("PillarsPlatform boot sequence starting …")

        # 1. Enable HiDPI scaling before QApplication is created
        os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"
        self.app = QApplication(sys.argv)

        # Set Application Icon
        from PySide6.QtGui import QIcon
        icon_path = os.path.join(os.getcwd(), "assets", "app_icon.png")
        if os.path.exists(icon_path):
            self.app.setWindowIcon(QIcon(icon_path))

        # Taskbar Fix for Windows
        if os.name == 'nt':
            try:
                import ctypes
                myappid = 'pillars.platform.v0.1.0'
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
            except Exception:
                pass

        # 2. Global Exception Hook — catches unhandled exceptions in any thread
        #    or slot that propagates past Qt's own error handling.
        sys.excepthook = _build_crash_handler(logger)
        logger.debug("sys.excepthook installed.")

        # 3. Initialize Global Services
        logger.info("Initialising platform services …")
        self._setup_services()
        logger.info("Platform services ready.")

        # 4. Run platform startup checks (PARA folders, task links, overdue)
        logger.info("Running startup health checks …")
        try:
            issues = run_startup_checks(ServiceLocator())
            if issues:
                logger.warning(
                    "Startup checks found %d issue(s): %s",
                    len(issues),
                    "; ".join(str(i) for i in issues),
                )
            else:
                logger.info("Startup checks passed — no issues found.")
        except Exception as e:
            logger.error("Startup checks raised an exception: %s", e, exc_info=True)

        # 5. Create Main Shell
        logger.info("Building main window …")
        try:
            self.main_window = MainWindow(ServiceLocator())
            self.main_window.show()
            logger.info("Main window displayed successfully.")
        except Exception as e:
            logger.critical("Failed to build main window: %s", e, exc_info=True)
            raise  # Let the excepthook show the dialog

    def _setup_services(self):
        """Configure and register all core platform services."""
        # Register EventBus
        event_bus = EventBus()
        ServiceLocator.register("bus", event_bus)
        logger.debug("EventBus registered.")

        # Register ConfigManager
        config_path = os.path.join(os.getcwd(), "config", "settings.json")
        config_manager = ConfigManager(config_path)
        config_manager.load()
        ServiceLocator.register("config", config_manager)
        logger.debug("ConfigManager registered (path=%s).", config_path)

        # Register ActivityLogger (JSONL audit trail — distinct from Python logging)
        log_path = os.path.join(os.getcwd(), "logs", "activity.jsonl")
        activity_logger = ActivityLogger(log_path)
        ServiceLocator.register("logger", activity_logger)
        logger.debug("ActivityLogger registered.")

        # Register ThemeManager
        theme_dir = os.path.join(os.getcwd(), "themes")
        theme_manager = ThemeManager(theme_dir)
        theme_name = config_manager.get("platform.theme", "dark_neon")
        theme_manager.load_theme(theme_name)
        theme_manager.apply_theme(self.app)
        ServiceLocator.register("theme", theme_manager)
        logger.debug("ThemeManager registered (theme=%s).", theme_name)

        # Register AppRegistry and discover plugins
        apps_dir = os.path.join(os.getcwd(), "apps")
        registry = AppRegistry(apps_dir)
        registry.discover_and_load(ServiceLocator())
        ServiceLocator.register("registry", registry)
        logger.debug("AppRegistry registered — %d app(s) discovered.", len(registry.get_all_apps()))

    def run(self):
        """Invoke the Qt event loop."""
        logger.info("Entering Qt event loop.")
        exit_code = self.app.exec()
        logger.info("Qt event loop exited with code %d.", exit_code)
        return exit_code


def main():
    """Main procedure."""
    platform = PillarsPlatform()
    sys.exit(platform.run())


if __name__ == "__main__":
    main()
