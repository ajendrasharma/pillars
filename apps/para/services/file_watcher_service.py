import os
import threading
from PySide6.QtCore import QObject, Signal, Slot
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class WatchdogHandler(FileSystemEventHandler):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def on_modified(self, event):
        self.callback(event)

    def on_created(self, event):
        self.callback(event)

    def on_deleted(self, event):
        self.callback(event)

    def on_moved(self, event):
        self.callback(event)

class FileWatcherService(QObject):
    # This signal will trigger UI updates
    file_changed = Signal(object)

    def __init__(self):
        super().__init__()
        self.observer = Observer()
        self.watches = {}
        self._started = False

    def start_watching(self, path):
        if path in self.watches:
            return
        handler = WatchdogHandler(self.on_watchdog_event)
        watch = self.observer.schedule(handler, path, recursive=True)
        self.watches[path] = watch
        if not self._started:
            try:
                self.observer.start()
                self._started = True
            except RuntimeError:
                # If it's already running or stopped, we can't start it again
                pass

    def stop_watching(self, path):
        if path in self.watches:
            self.observer.unschedule(self.watches[path])
            del self.watches[path]

    def clear_watches(self):
        self.observer.unschedule_all()
        self.watches.clear()

    def stop_all(self):
        self.observer.stop()
        try:
            self.observer.join()
        except RuntimeError:
            pass

    def on_watchdog_event(self, event):
        # We handle this event on a worker thread, then emit the signal
        self.file_changed.emit(event)
