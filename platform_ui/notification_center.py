from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QGraphicsOpacityEffect, QHBoxLayout
from PySide6.QtCore import Qt, QPropertyAnimation, QTimer, QPoint, QEasingCurve, QRect, Property
from PySide6.QtGui import QColor


class Toast(QWidget):
    """
    Animated tray-style notification window for non-intrusive feedback.
    """

    def __init__(self, message: str, parent=None, duration: int = 3000):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setObjectName("NotificationToast")
        
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(15, 10, 15, 10)
        
        self.label = QLabel(message)
        self.label.setWordWrap(True)
        self.layout.addWidget(self.label)
        
        # Opacity setup for fade animation
        self.opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity_effect)
        self.opacity_effect.setOpacity(0)

        # Timer for self-destruction
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._fade_out)
        self.timer.start(duration)
        
        self._fade_in()

    def _fade_in(self):
        """Smoothly fade the notification into view."""
        self.animation = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.animation.setDuration(500)
        self.animation.setStartValue(0)
        self.animation.setEndValue(1)
        self.animation.setEasingCurve(QEasingCurve.OutCubic)
        self.animation.start()

    def _fade_out(self):
        """Smoothly fade the notification out of view and delete it."""
        self.animation = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.animation.setDuration(500)
        self.animation.setStartValue(1)
        self.animation.setEndValue(0)
        self.animation.setEasingCurve(QEasingCurve.InCubic)
        self.animation.finished.connect(self.close)
        self.animation.start()


class NotificationCenter(QWidget):
    """
    Manager class that redirects platform messages to the persistent Status Bar 
    at the bottom of the window, avoiding intrusive overlays.
    """

    def __init__(self, service_locator, parent=None):
        super().__init__(parent)
        self.service_locator = service_locator
        self.parent_window = parent

    def show_message(self, message: str, duration: int = 4000):
        """Redirect the message to the platform-wide status bar via the EventBus."""
        bus = self.service_locator.get("bus")
        if bus:
            bus.publish("status_message", {"message": message, "timeout": duration})
        else:
            # Fallback for parent window's own status bar if bus is missing
            if self.parent_window and hasattr(self.parent_window, 'status_bar'):
                self.parent_window.status_bar.showMessage(message, duration)
