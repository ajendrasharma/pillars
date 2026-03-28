import os
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, 
    QPushButton, QComboBox, QFileDialog, QFormLayout, QGroupBox, QScrollArea, QWidget
)
from PySide6.QtCore import Qt

class SettingsDialog(QDialog):
    """
    Global settings dialog for configuring themes, storage paths, 
    and other platform preferences for all micro-apps.
    """

    def __init__(self, service_locator, parent=None):
        super().__init__(parent)
        self.service_locator = service_locator
        self.config = service_locator.get("config")
        self.theme_manager = service_locator.get("theme")
        
        self.setWindowTitle("Preferences")
        self.setMinimumWidth(600)
        self.setMinimumHeight(500)
        self.setObjectName("SettingsDialog")
        
        self.path_inputs = {}
        self._setup_ui()
        self._load_current_settings()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)
        
        # Scroll area for various settings
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll.setWidget(scroll_content)
        
        # --- Appearance ---
        appearance_group = QGroupBox("Appearance")
        appearance_layout = QFormLayout(appearance_group)
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark Neon", "Light", "Gray"])
        appearance_layout.addRow("Theme:", self.theme_combo)
        scroll_layout.addWidget(appearance_group)
        
        # --- PARA Storage ---
        para_group = QGroupBox("PARA File Manager")
        para_layout = QFormLayout(para_group)
        self._add_path_row(para_layout, "Base Directory", "para.base_dir")
        self._add_path_row(para_layout, "Projects", "para.projects_path")
        self._add_path_row(para_layout, "Areas", "para.areas_path")
        self._add_path_row(para_layout, "Resources", "para.resources_path")
        self._add_path_row(para_layout, "Archives", "para.archives_path")
        self._add_path_row(para_layout, "Inbox", "para.inbox_path")
        self._add_path_row(para_layout, "Downloads", "para.downloads_path")
        scroll_layout.addWidget(para_group)
        
        # --- YouTube Hub Storage ---
        yt_group = QGroupBox("YouTube Media Hub")
        yt_layout = QFormLayout(yt_group)
        self._add_path_row(yt_layout, "Video Downloads", "youtube.video_download_path")
        self._add_path_row(yt_layout, "Transcripts", "youtube.transcript_path")
        scroll_layout.addWidget(yt_group)
        
        # --- Tasks Storage ---
        tasks_group = QGroupBox("Tasks Planner")
        tasks_layout = QFormLayout(tasks_group)
        self._add_path_row(tasks_layout, "Database File", "tasks.database_path", is_file=True)
        scroll_layout.addWidget(tasks_group)
        
        scroll_layout.addStretch()
        main_layout.addWidget(scroll)
        
        # --- Buttons ---
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        
        self.save_button = QPushButton("Save && Apply")
        self.save_button.clicked.connect(self.accept)
        self.save_button.setDefault(True)
        
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.reject)
        
        buttons_layout.addWidget(self.cancel_button)
        buttons_layout.addWidget(self.save_button)
        main_layout.addLayout(buttons_layout)

    def _add_path_row(self, layout, label_text, config_key, is_file=False):
        row_layout = QHBoxLayout()
        edit = QLineEdit()
        browse_btn = QPushButton("Browse")
        browse_btn.clicked.connect(lambda: self._browse_path(edit, is_file))
        row_layout.addWidget(edit)
        row_layout.addWidget(browse_btn)
        layout.addRow(f"{label_text}:", row_layout)
        self.path_inputs[config_key] = edit

    def _browse_path(self, edit, is_file):
        if is_file:
            file_path, _ = QFileDialog.getOpenFileName(self, "Select File", edit.text(), "JSON Files (*.json)")
            if file_path:
                edit.setText(os.path.normpath(file_path))
        else:
            directory = QFileDialog.getExistingDirectory(self, "Select Directory", edit.text())
            if directory:
                edit.setText(os.path.normpath(directory))

    def _load_current_settings(self):
        # Current Theme
        current_theme = self.config.get("platform.theme", "dark_neon")
        theme_map = {"dark_neon": 0, "light": 1, "gray": 2}
        self.theme_combo.setCurrentIndex(theme_map.get(current_theme, 0))
        
        # Current Paths
        home = os.path.expanduser("~")
        def_para = os.path.join(home, "PILLARS_PARA")
        def_yt = os.path.join(home, "PILLARS_YouTube")
        def_tasks = os.path.join(os.getcwd(), "apps", "tasks", "data", "tasks.json")
        
        for key, edit in self.path_inputs.items():
            if "para." in key:
                default = os.path.join(def_para, key.split(".")[-1].capitalize().replace("_path", ""))
                if "base_dir" in key: default = def_para
                val = self.config.get(key, default)
            elif "youtube." in key:
                if "video" in key: val = self.config.get(key, os.path.join(def_yt, "Downloads"))
                else: val = self.config.get(key, os.path.join(def_yt, "Scripts"))
            elif "tasks." in key:
                val = self.config.get(key, def_tasks)
            else:
                val = ""
            edit.setText(val)

    def get_settings(self):
        theme_map = {0: "dark_neon", 1: "light", 2: "gray"}
        settings = {
            "platform.theme": theme_map.get(self.theme_combo.currentIndex())
        }
        for key, edit in self.path_inputs.items():
            settings[key] = edit.text()
        return settings
