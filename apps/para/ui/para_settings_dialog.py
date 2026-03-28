import os
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
    QLineEdit, QPushButton, QFileDialog, QFormLayout, QDialogButtonBox, QMessageBox
)
from apps.para.models.para_config_model import ParaConfig


class ParaSettingsDialog(QDialog):
    def __init__(self, config: ParaConfig, config_manager, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Configure PARA Paths")
        self.setMinimumWidth(500)
        self.config = config
        self.config_manager = config_manager
        
        self.path_inputs = {}
        
        layout = QVBoxLayout(self)
        
        form_layout = QFormLayout()
        
        pillars = [
            ("Base PARA Folder", "base_dir"),
            ("Downloads", "downloads_path"),
            ("Inbox", "inbox_path"),
            ("Projects", "projects_path"),
            ("Areas", "areas_path"),
            ("Resources", "resources_path"),
            ("Archives", "archives_path")
        ]
        
        for label, attr_name in pillars:
            current_path = getattr(self.config, attr_name) if hasattr(self.config, attr_name) else self.config_manager.get(f"para.{attr_name}", "")
            
            row_layout = QHBoxLayout()
            path_edit = QLineEdit(current_path)
            path_edit.setReadOnly(False) # Allow manual edit too
            self.path_inputs[attr_name] = path_edit
            
            if attr_name == "base_dir":
                path_edit.setPlaceholderText("Primary PARA Root (e.g. C:\\PARA)")
                path_edit.setStyleSheet("font-weight: bold; border: 1px solid #00f0ff;")
                path_edit.textChanged.connect(self._on_base_dir_changed)
            
            browse_btn = QPushButton("Browse...")
            browse_btn.clicked.connect(lambda _, e=path_edit: self.browse_folder(e))
            
            row_layout.addWidget(path_edit)
            row_layout.addWidget(browse_btn)
            
            form_layout.addRow(QLabel(label), row_layout)
            
        layout.addLayout(form_layout)
        
        self.button_box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self.button_box.accepted.connect(self.save_settings)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)
        
    def _on_base_dir_changed(self, new_base: str):
        if not new_base:
            return
            
        def update_if_standard(attr, suffix):
            field = self.path_inputs.get(attr)
            if field:
                # Only update if current path was relative to the OLD base or empty
                # For simplicity, we'll just update them all if the user changes the Root.
                field.setText(os.path.join(new_base, suffix))
                
        # Follow the standard numbering pattern seen in the user's setup
        update_if_standard("downloads_path", "0 Downloads")
        update_if_standard("inbox_path", "0 Inbox")
        update_if_standard("projects_path", "1 Projects")
        update_if_standard("areas_path", "2 Areas")
        update_if_standard("resources_path", "3 Resources")
        update_if_standard("archives_path", "4 Archives")

    def browse_folder(self, line_edit: QLineEdit):
        folder = QFileDialog.getExistingDirectory(self, "Select Directory", line_edit.text())
        if folder:
            # Convert to absolute mapped path
            line_edit.setText(os.path.abspath(folder))

    def save_settings(self):
        # Update config object and config manager
        for attr, field in self.path_inputs.items():
            new_path = field.text()
            # Ensure the directory actually exists
            if not os.path.exists(new_path):
                try:
                    os.makedirs(new_path, exist_ok=True)
                except Exception as e:
                    QMessageBox.warning(self, "Error", f"Could not create directory {new_path}:\n{e}")
                    return
            
            setattr(self.config, attr, new_path)
            self.config_manager.set(f"para.{attr}", new_path)
            
        self.config_manager.save()
        self.accept()
