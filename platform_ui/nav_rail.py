from PySide6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QButtonGroup, QSpacerItem, QSizePolicy
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QIcon


class NavRail(QWidget):
    """
    Vertical sidebar for switching between different plugin apps.
    Emits a signal when an app is selected.
    """

    app_selected = Signal(str)  # Emits (app_id)
    settings_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("NavRail")
        self.setFixedWidth(72)
        
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 20, 0, 20)
        self.layout.setSpacing(10)
        self.layout.setAlignment(Qt.AlignTop | Qt.AlignCenter)

        self.button_group = QButtonGroup(self)
        self.button_group.setExclusive(True)
        self.button_group.buttonClicked.connect(self._on_button_clicked)
        
        self.buttons = []
        
        # Initial stretch to push everything down
        self.layout.addStretch(1)
        
        # Build settings button
        self.settings_btn = QPushButton()
        self.settings_btn.setObjectName("NavSettingsButton")
        self.settings_btn.setToolTip("Preferences")
        self.settings_btn.setFixedSize(QSize(56, 56))
        self.settings_btn.setIconSize(QSize(40, 40))
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        
        icon_path = os.path.join(os.getcwd(), "assets", "settings_icon_final.png")
        if os.path.exists(icon_path):
            self.settings_btn.setIcon(QIcon(icon_path))
        else:
            self.settings_btn.setText("⚙")
            
        self.settings_btn.clicked.connect(self.settings_requested.emit)
        self.layout.addWidget(self.settings_btn)

    def add_app_button(self, app_id: str, app_name: str, icon_path: str):
        """Add a navigation button for a registered app."""
        button = QPushButton()
        button.setObjectName("NavButton")
        button.setCheckable(True)
        button.setToolTip(app_name)
        button.setFixedSize(QSize(56, 56))
        button.setIconSize(QSize(30, 30))
        button.setCursor(Qt.PointingHandCursor)
        
        if icon_path and os.path.exists(icon_path):
            button.setIcon(QIcon(icon_path))
        
        # Store app_id in dynamic property for easy access
        button.setProperty("app_id", app_id)
        
        # Insert button before the stretch (which is at index 0)
        # So it goes [Apps...], Stretch, Settings
        self.layout.insertWidget(self.layout.count() - 2, button)
        self.button_group.addButton(button)
        self.buttons.append(button)

    def _on_button_clicked(self, button: QPushButton):
        """Notify the platform when an app is selected."""
        app_id = button.property("app_id")
        self.app_selected.emit(app_id)


import os
