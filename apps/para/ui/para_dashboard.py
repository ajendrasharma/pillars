import os
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QDialog
from PySide6.QtCore import Qt
from apps.para.models.para_config_model import ParaConfig
from apps.para.ui.pillar_panel import PillarPanel
from apps.para.services.file_operations_service import FileOperationsService
from apps.para.services.file_watcher_service import FileWatcherService
from apps.para.converters.md_to_ipynb import MarkdownToNotebookConverter
from apps.para.converters.ipynb_to_md import NotebookToMarkdownConverter
from apps.para.ui.para_settings_dialog import ParaSettingsDialog

class ParaDashboard(QWidget):
    def __init__(self, service_locator, config: ParaConfig, parent=None):
        super().__init__(parent)
        self.service_locator = service_locator
        self.config = config
        self.event_bus = service_locator.get("bus")
        self.file_ops = FileOperationsService(self.event_bus)
        self.file_watcher = FileWatcherService()

        # Main dashboard layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)
        
        # Dashboard Content Row (Splitter + Visibility Sidebar)
        dashboard_row = QHBoxLayout()
        dashboard_row.setSpacing(10)
        
        # Left: Flexible Splitter
        from PySide6.QtWidgets import QSplitter
        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setHandleWidth(1)
        self.splitter.setStyleSheet("QSplitter::handle { background: #2c2c36; }")
        dashboard_row.addWidget(self.splitter, stretch=1)

        # Right: Visibility Control Sidebar
        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(180)
        self.sidebar.setObjectName("ParaSidebar")
        self.sidebar.setStyleSheet("""
            #ParaSidebar { background: #0e0e1a; border: 1px solid #2c2c36; border-radius: 8px; }
            QLabel#SidebarTitle { color: #00f0ff; font-weight: 800; font-size: 10px; letter-spacing: 1px; padding: 10px 0; }
            QCheckBox { color: #e0e0e0; font-size: 12px; padding: 6px; }
            QCheckBox::indicator { border: 1px solid #2c2c36; background: #1a1a2a; border-radius: 4px; width: 14px; height: 14px; }
            QCheckBox::indicator:checked { background: #58a6ff; }
        """)
        
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(12, 12, 12, 12)
        sidebar_layout.setSpacing(4)
        
        sb_header = QLabel("👁️  PILLAR VISIBILITY")
        sb_header.setObjectName("SidebarTitle")
        sidebar_layout.addWidget(sb_header)

        self.panels = {}
        self.pillar_attrs = {}
        
        # Pillar sequence: Downloads -> Inbox -> Projects -> Areas -> Resources -> Archives
        pillars = [
            ("DOWNLOADS", "pillar_downloads", self.config.downloads_path or os.path.join(self.config.base_dir, "Downloads"), "📥", "downloads_path"),
            ("INBOX", "pillar_inbox", self.config.inbox_path, "📥", "inbox_path"),
            ("PROJECTS", "pillar_projects", self.config.projects_path, "🎯", "projects_path"),
            ("AREAS", "pillar_areas", self.config.areas_path, "🌍", "areas_path"),
            ("RESOURCES", "pillar_resources", self.config.resources_path, "📚", "resources_path"),
            ("ARCHIVES", "pillar_archives", self.config.archives_path, "📦", "archives_path"),
        ]

        from PySide6.QtWidgets import QCheckBox
        for title, object_name, path, icon, attr_name in pillars:
            os.makedirs(path, exist_ok=True)
            panel = PillarPanel(title, path, object_name, icon)
            panel.file_dropped.connect(self.on_file_dropped)
            panel.file_deleted.connect(self.on_file_deleted)
            panel.file_conversion_requested.connect(self.on_file_conversion_requested)
            
            self.splitter.addWidget(panel)
            self.file_watcher.start_watching(path)
            self.panels[title] = panel
            self.pillar_attrs[title] = attr_name
            
            # Sidebar Visibility Toggle
            cb = QCheckBox(f"{icon}  {title.capitalize()}")
            cb.setChecked(True)
            cb.toggled.connect(lambda checked, p=panel: p.setVisible(checked))
            sidebar_layout.addWidget(cb)

        sidebar_layout.addStretch()
        dashboard_row.addWidget(self.sidebar)
        
        main_layout.addLayout(dashboard_row, stretch=1)
        
        # Converters
        self.md_to_ipynb = MarkdownToNotebookConverter()
        self.ipynb_to_md = NotebookToMarkdownConverter()
        
        # Interconnectivity
        self.event_bus.subscribe("task_highlight_file", self._on_jump_to_file)

    def _on_jump_to_file(self, data: dict):
        path = data.get("path")
        if not path:
            return
            
        path = os.path.normpath(path)
        # Find which pillar this path belongs to
        for title, panel in self.panels.items():
            if path.startswith(os.path.normpath(panel.root_path)):
                panel.reveal_path(path)
                break

    def open_settings(self):
        from core.service_locator import ServiceLocator
        logger = ServiceLocator.get("logger")
        if logger:
            logger.log_action("para", "OPEN_SETTINGS")

        config_manager = self.service_locator.get("config")
        # Try to use current widget window as parent, fallback to self
        dialog = ParaSettingsDialog(self.config, config_manager, self.window() or self)
        if dialog.exec() == QDialog.Accepted:
            if logger:
                logger.log_action("para", "SETTINGS_UPDATED")
            # Refresh all pillar paths without tearing down the background thread
            self.file_watcher.clear_watches()
            for title, panel in self.panels.items():
                attr_name = self.pillar_attrs[title]
                new_path = getattr(self.config, attr_name)
                panel.update_root_path(new_path)
                self.file_watcher.start_watching(new_path)

    def on_file_dropped(self, src_path, dst_dir):
        src_path = os.path.normpath(src_path)
        dst_dir = os.path.normpath(dst_dir)
        dst_path = os.path.join(dst_dir, os.path.basename(src_path))
        
        if os.path.abspath(src_path) == os.path.abspath(dst_path):
            return
            
        print(f"[PARA] Request move: {src_path} -> {dst_path}")
        try:
            self.file_ops.move_file(src_path, dst_path)
        except Exception as e:
            print(f"Error moving file: {e}")

    def on_file_deleted(self, path):
        path = os.path.normpath(path)
        print(f"[PARA] Request delete: {path}")
        try:
            self.file_ops.delete_file(path)
        except Exception as e:
            print(f"Error deleting file: {e}")

    def on_file_conversion_requested(self, src_path, target_ext):
        src_path = os.path.normpath(src_path)
        base, old_ext = os.path.splitext(src_path)
        dst_path = f"{base}{target_ext}"
        
        # Prevent overwriting if they are the same
        if src_path == dst_path:
            return

        print(f"[PARA] Converting {src_path} -> {dst_path}")
        success = False
        
        if target_ext == ".ipynb":
            success = self.md_to_ipynb.convert(src_path, dst_path)
        elif target_ext == ".md":
            success = self.ipynb_to_md.convert(src_path, dst_path)

        if success:
            from core.service_locator import ServiceLocator
            logger = ServiceLocator.get("logger")
            if logger:
                logger.log_action("para", "CONVERT_SUCCESS", {"src": src_path, "dst": dst_path})

            # Publish to event bus for UI feedback
            self.event_bus.publish("status_message", {
                "message": f"Successfully converted to {os.path.basename(dst_path)}",
                "timeout": 3000
            })
        else:
            from core.service_locator import ServiceLocator
            logger = ServiceLocator.get("logger")
            if logger:
                logger.log_action("para", "CONVERT_FAILED", {"src": src_path, "target": target_ext})

            self.event_bus.publish("status_message", {
                "message": f"FAILED to convert {os.path.basename(src_path)}",
                "timeout": 5000
            })

    def get_settings_button(self) -> QPushButton:
        btn = QPushButton("⚙ Configure Paths")
        btn.setStyleSheet("""
            QPushButton { background: #1a1a2a; border: 1px solid #2c2c36;
                          border-radius: 6px; color: #e0e0e0; font-size: 11px; padding: 6px 14px; }
            QPushButton:hover { background: #1c1c2c; border-color: #00f0ff; }
        """)
        btn.clicked.connect(self.open_settings)
        return btn

    def cleanup(self):
        self.file_watcher.stop_all()
