from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Signal
from typing import Any

logger = logging.getLogger("pillars.core.event_bus")


class EventBus(QObject):
    """
    A platform-wide pub/sub signal bus that handles cross-app communication.
    Plugins use the EventBus to exchange messages without importing each other.

    Subscribers whose callbacks raise exceptions are *not* allowed to crash the
    bus; errors are caught and logged so other subscribers still receive the event.
    """

    # Generic signal that carries (event_name, payload_data)
    global_signal = Signal(str, object)

    def __init__(self):
        super().__init__()
        # Map original callback -> list of wrappers for name-based filtering
        self._wrappers: dict = {}

    def publish(self, event_name: str, payload: Any = None):
        """Broadcast an event with optional data payload."""
        logger.debug("EventBus: emitting '%s'", event_name)
        self.global_signal.emit(event_name, payload)

    def subscribe(self, event_name: str, callback):
        """
        Subscribe a callback function to the global signal.
        The callback should accept a single positional argument: ``payload``.

        Exceptions raised inside the callback are caught and logged so that one
        broken subscriber cannot silently kill the event bus or other subscribers.
        """
        def wrapper(name: str, data: Any):
            if name != event_name:
                return
            try:
                callback(data)
            except Exception as exc:
                logger.error(
                    "EventBus: subscriber callback raised an exception "
                    "(event='%s', callback=%r): %s",
                    event_name,
                    callback,
                    exc,
                    exc_info=True,
                )

        self.global_signal.connect(wrapper)

        if callback not in self._wrappers:
            self._wrappers[callback] = []
        self._wrappers[callback].append(wrapper)

        logger.debug(
            "EventBus: registered subscriber for '%s' (%r)", event_name, callback
        )

    def unsubscribe(self, callback):
        """Disconnect all wrappers for a previously subscribed callback."""
        if callback in self._wrappers:
            for wrapper in self._wrappers[callback]:
                try:
                    self.global_signal.disconnect(wrapper)
                except (TypeError, RuntimeError):
                    pass
            del self._wrappers[callback]
            logger.debug("EventBus: unsubscribed %r", callback)
