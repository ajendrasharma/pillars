from PySide6.QtWidgets import QStackedWidget, QWidget, QVBoxLayout


class AppContainer(QStackedWidget):
    """
    Main display area for the platform shell that switches between 
    active app widgets as they are selected from the NavRail.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("AppContainer")
        
        # Placeholder view when no app is selected
        self.placeholder_view = QWidget()
        self.placeholder_layout = QVBoxLayout(self.placeholder_view)
        
        # In a real scenario, we'd add branding or a welcome message here
        self.addWidget(self.placeholder_view)

    def mount_app(self, app_widget: QWidget):
        """Add an app's view to the stack and return its index."""
        index = self.addWidget(app_widget)
        return index

    def show_app(self, index: int):
        """Switch the visible widget to the requested index."""
        self.setCurrentIndex(index)
