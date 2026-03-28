import os
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
    QLineEdit, QPushButton, QFileDialog, QFormLayout, QDialogButtonBox, QMessageBox
)

class YouTubeSettingsDialog(QDialog):
    def __init__(self, config_manager, parent=None):
        super().__init__(parent)
        self.setWindowTitle("YouTube Hub Settings")
        self.setMinimumWidth(500)
        self.config_manager = config_manager
        
        self.path_inputs = {}
        
        layout = QVBoxLayout(self)
        
        form_layout = QFormLayout()
        
        # Define the configurable paths
        home = os.path.expanduser("~")
        default_base = os.path.join(home, "PILLARS_YouTube")
        
        settings = [
            ("Video Downloads", "youtube.video_download_path", os.path.join(default_base, "Downloads")),
            ("Transcripts/Scripts", "youtube.transcript_path", os.path.join(default_base, "Scripts"))
        ]
        
        for label, config_key, default_val in settings:
            current_path = self.config_manager.get(config_key, default_val)
            
            row_layout = QHBoxLayout()
            path_edit = QLineEdit(current_path)
            path_edit.setReadOnly(True)
            self.path_inputs[config_key] = path_edit
            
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
        
    def browse_folder(self, line_edit: QLineEdit):
        folder = QFileDialog.getExistingDirectory(self, "Select Directory", line_edit.text())
        if folder:
            line_edit.setText(os.path.normpath(folder))

    def save_settings(self):
        for config_key, field in self.path_inputs.items():
            new_path = field.text()
            if not os.path.exists(new_path):
                try:
                    os.makedirs(new_path, exist_ok=True)
                except Exception as e:
                    QMessageBox.warning(self, "Error", f"Could not create directory {new_path}:\n{e}")
                    return
            
            self.config_manager.set(config_key, new_path)
            
        self.config_manager.save()
        self.accept()
