import os
from PySide6.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QFrame, QLabel, QStatusBar, QDialog
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon
from platform_ui.nav_rail import NavRail
from platform_ui.app_container import AppContainer
from platform_ui.settings_dialog import SettingsDialog
from platform_ui.notification_center import NotificationCenter


class MainWindow(QMainWindow):
    """
    Host window (Platform Shell) that manages navigation, application container, 
    and global notifications for the modular PILLARS suite.
    """

    def __init__(self, service_locator):
        super().__init__()
        self.service_locator = service_locator
        self.setWindowTitle("PILLARS Platform v0.1.0 Beta")
        self.setMinimumSize(QSize(1200, 800))
        
        # Set window icon
        logo_path = os.path.join(os.getcwd(), "assets", "app_icon.png")
        if os.path.exists(logo_path):
            self.setWindowIcon(QIcon(logo_path))
        
        # Core UI components
        self.nav_rail = NavRail(self)
        self.app_container = AppContainer(self)
        self.notification_center = NotificationCenter(self.service_locator, self)
        
        # Status Bar
        self.status_bar = self.statusBar()
        self.status_bar.setObjectName("MainStatusBar")
        self.status_bar.showMessage("Ready")
        
        # Header components
        self.header_icon = QLabel()
        self.header_icon.setFixedSize(32, 32)
        self.header_icon.setScaledContents(True)
        self.header_title = QLabel("PILLARS Platform")
        self.header_title.setObjectName("HeaderTitle")
        self.header_title.setStyleSheet("font-size: 18px; font-weight: bold; margin-left: 10px;")
        
        # Central layout setup
        self._setup_layout()
        
        # Connect signals
        self.nav_rail.app_selected.connect(self._on_app_selected)
        self.nav_rail.settings_requested.connect(self._show_settings_dialog)
        
        # Global Status Updates
        bus = self.service_locator.get("bus")
        bus.subscribe("status_message", self._update_status_bar)
        bus.subscribe("switch_app", lambda data: self._on_app_selected(data.get("app_id")))
        bus.subscribe("task_highlight_file", lambda data: self._on_app_selected("para_explorer"))
        
        # Map registered apps to container stack
        self._app_indices = {}
        self._initialize_apps()
        
        # Select the first app automatically
        apps = service_locator.get("registry").get_all_apps()
        if apps:
            self._on_app_selected(apps[0].app_id)
            self.nav_rail.buttons[0].setChecked(True)

    def _setup_layout(self):
        """Create the horizontal sidebar + vertical main content layout."""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Sidebar (NavRail)
        main_layout.addWidget(self.nav_rail)
        
        # Content panel (Header + AppContainer)
        content_panel = QFrame()
        content_layout = QVBoxLayout(content_panel)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        
        # Header Bar
        header_bar = QFrame()
        header_bar.setObjectName("AppHeader")
        header_bar.setFixedHeight(60)
        header_layout = QHBoxLayout(header_bar)
        header_layout.setContentsMargins(20, 0, 20, 0)
        header_layout.setSpacing(15)
        
        header_layout.addWidget(self.header_icon)
        header_layout.addWidget(self.header_title)
        header_layout.addStretch()
        
        # New unified toolbar container for app-specific buttons
        self.toolbar_container = QWidget()
        self.toolbar_layout = QHBoxLayout(self.toolbar_container)
        self.toolbar_layout.setContentsMargins(0, 0, 0, 0)
        self.toolbar_layout.setSpacing(10)
        header_layout.addWidget(self.toolbar_container)
        
        content_layout.addWidget(header_bar)
        
        # App view stack
        content_layout.addWidget(self.app_container)
        
        main_layout.addWidget(content_panel, 1)

    def _initialize_apps(self):
        """Populate the sidebar and container with discovered plugin apps."""
        registry = self.service_locator.get("registry")
        all_apps = registry.get_all_apps()
        
        for app in all_apps:
            # Add navigation button to sidebar
            self.nav_rail.add_app_button(
                app.app_id, 
                app.app_name, 
                app.app_icon_path
            )
            
            # Mount the app's main view into the stack
            main_view = app.get_main_view()
            index = self.app_container.mount_app(main_view)
            self._app_indices[app.app_id] = index

    def _on_app_selected(self, app_id: str):
        """Handle app selection in the NavRail by switching the visible widget."""
        index = self._app_indices.get(app_id)
        if index is not None:
            self.app_container.show_app(index)
            
            # Update header title and icon
            registry = self.service_locator.get("registry")
            app = registry.get_app(app_id)
            
            # Clear previous app toolbar
            while self.toolbar_layout.count():
                item = self.toolbar_layout.takeAt(0)
                if item.widget():
                    item.widget().setParent(None)

            if app:
                self.header_title.setText(app.app_name)
                if app.app_icon_path and os.path.exists(app.app_icon_path):
                    self.header_icon.setPixmap(QIcon(app.app_icon_path).pixmap(32, 32))
                else:
                    self.header_icon.clear()
                    
                # Load New unified app toolbar
                tb = app.get_app_toolbar()
                if tb:
                    self.toolbar_layout.addWidget(tb)
            
            # Show a toast and update status bar
            self.notification_center.show_message(f"Switched to {app.app_name}")
            self.status_bar.showMessage(f"Active App: {app.app_name}")

    def show_notification(self, message: str, duration: int = 3000):
        """Access global notification toast system."""
        self.notification_center.show_message(message, duration)

    def _update_status_bar(self, data: dict):
        """Set the message on the platform-wide status bar."""
        message = data.get("message", "")
        timeout = data.get("timeout", 5000)
        self.status_bar.showMessage(message, timeout)

    def _show_settings_dialog(self):
        """Invoke the global configuration modal."""
        dialog = SettingsDialog(self.service_locator, self)
        if dialog.exec() == QDialog.Accepted:
            new_settings = dialog.get_settings()
            
            # Persist all settings to config manager
            config_manager = self.service_locator.get("config")
            for key, val in new_settings.items():
                config_manager.set(key, val)
            config_manager.save()
            
            # Handle theme change immediately
            theme_manager = self.service_locator.get("theme")
            new_theme = new_settings.get("platform.theme")
            
            if theme_manager and new_theme and new_theme != theme_manager.current_theme_name:
                theme_manager.load_theme(new_theme)
                theme_manager.apply_theme(self)
                self.show_notification(f"Theme switched to {new_theme.replace('_', ' ').capitalize()}")
            
            # Notify all apps that configuration has updated
            event_bus = self.service_locator.get("bus")
            if event_bus:
                event_bus.publish("config_updated", new_settings)
            
            self.show_notification("Platform settings saved")
