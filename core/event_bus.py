from PySide6.QtCore import QObject, Signal, Slot
from typing import Any


class EventBus(QObject):
    """
    A platform-wide pub/sub signal bus that handles cross-app communication.
    Plugins use the EventBus to exchange messages without importing each other.
    """
    
    # Generic signal that carries (event_name, payload_data)
    # The payload_data can be any Python dictionary or object.
    global_signal = Signal(str, object)

    def __init__(self):
        super().__init__()
        # Map original callback -> list of wrappers for name-based filtering
        self._wrappers = {}

    def publish(self, event_name: str, payload: Any = None):
        """Broadcast an event with optional data payload."""
        self.global_signal.emit(event_name, payload)

    def subscribe(self, event_name: str, callback):
        """
        Subscribe a callback function to the global signal.
        The callback should accept (event_name, payload).
        """
        # Create a filtered wrapper
        def wrapper(name, data):
            if name == event_name:
                callback(data)

        # Connect the wrapper
        self.global_signal.connect(wrapper)
        
        # Track for unsubscription
        if callback not in self._wrappers:
            self._wrappers[callback] = []
        self._wrappers[callback].append(wrapper)

    def unsubscribe(self, callback):
        """Disconnect all wrappers for a previously subscribed callback."""
        if callback in self._wrappers:
            for wrapper in self._wrappers[callback]:
                try:
                    self.global_signal.disconnect(wrapper)
                except (TypeError, RuntimeError):
                    pass
            del self._wrappers[callback]
