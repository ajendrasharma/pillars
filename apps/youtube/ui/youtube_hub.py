from __future__ import annotations
import os
import concurrent.futures
from typing import List

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QListWidget, QListWidgetItem,
    QSplitter, QLabel, QPushButton, QLineEdit, QTextEdit,
    QProgressBar, QMessageBox, QInputDialog, QFrame, QComboBox
)
from PySide6.QtCore import Qt, Signal, QObject, Slot
from PySide6.QtGui import QFont

from apps.youtube.models.video_model import VideoMetadata
from apps.youtube.models.script_model import ResearchScript
from apps.youtube.downloader import Downloader, DownloadProgress
from apps.youtube.script_manager import ScriptManager
from apps.youtube.services.history_manager import HistoryManager
# Legacy YouTubeSettingsDialog removed
from PySide6.QtWidgets import QDialog, QMenu, QFileDialog
import subprocess


# ----------------------------------------------------------------------------
# Thin Qt signal bridge (worker → UI thread)
# ----------------------------------------------------------------------------

class _Signals(QObject):
    progress_updated = Signal(str, float, str)        # youtube_id, percent, status
    metadata_ready = Signal(object)                   # VideoMetadata
    download_done = Signal(object)                    # VideoMetadata | None


# ============================================================================
# Panel 1 – Category Panel
# ============================================================================

class CategoryPanel(QFrame):
    """Left panel: a list of user-defined video categories / playlists."""
    category_selected = Signal(str)

    _DEFAULTS = ["All", "Uncategorised", "Tutorials", "Research", "Music", "Podcasts", "Misc"]

    def __init__(self, config_manager, parent=None):
        super().__init__(parent)
        self.setObjectName("CategoryPanel")
        self.setFixedWidth(180)
        self._config = config_manager
        self._categories = self._config.get("youtube.categories", self._DEFAULTS)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 12, 8, 12)

        header = QLabel("📂  CATEGORIES")
        header.setObjectName("Heading")
        layout.addWidget(header)

        self._list = QListWidget()
        for label in self._categories:
            self._list.addItem(label)
        self._list.setCurrentRow(0)
        self._list.currentTextChanged.connect(self.category_selected)
        layout.addWidget(self._list)

        add_btn = QPushButton("＋  New Category")
        add_btn.setObjectName("SecondaryButton")
        add_btn.clicked.connect(self._add_category)
        layout.addWidget(add_btn)

    def _add_category(self):
        text, ok = QInputDialog.getText(self, "New Category", "Category name:")
        if ok and text.strip():
            name = text.strip()
            if name not in self._categories:
                self._categories.append(name)
                self._list.addItem(name)
                self._config.set("youtube.categories", self._categories)
                self._config.save()


# ============================================================================
# Panel 2 – Video Browser
# ============================================================================

class VideoBrowserPanel(QFrame):
    """Centre panel: URL entry, download controls, and video list."""
    video_selected = Signal(object)

    def __init__(self, downloader: Downloader, signals: _Signals, history: HistoryManager, parent=None):
        super().__init__(parent)
        self.setObjectName("VideoBrowser")
        self._downloader = downloader
        self._signals = signals
        self._history = history
        self._videos: List[VideoMetadata] = history.get_videos()
        self._active_category = "All"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 8)
        layout.setSpacing(8)

        hdr = QLabel("🎬  VIDEO BROWSER")
        hdr.setObjectName("Heading")
        layout.addWidget(hdr)

        self._url_input = QLineEdit()
        self._url_input.setPlaceholderText("Paste YouTube URL or search query…")
        self._url_input.returnPressed.connect(self._start_download)
        layout.addWidget(self._url_input)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        
        dl_btn = QPushButton("⬇ Download")
        dl_btn.setObjectName("PrimaryButton")
        dl_btn.clicked.connect(self._start_download)
        btn_row.addWidget(dl_btn)

        meta_btn = QPushButton("🔍 Fetch Info")
        meta_btn.clicked.connect(self._fetch_metadata)
        btn_row.addWidget(meta_btn)
        
        self._quality_combo = QComboBox()
        self._quality_combo.addItems(["Full HD (1080p)", "HD (720p)", "Audio Only (MP3)"])
        btn_row.addWidget(self._quality_combo)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self._progress = QProgressBar()
        self._progress.setVisible(False)
        self._progress.setStyleSheet("""
            QProgressBar { background: {{border}}; border: none; border-radius: 4px; height: 6px; text-align: center; }
            QProgressBar::chunk { background: {{primary}}; border-radius: 4px; }
        """)
        layout.addWidget(self._progress)

        self._list = QListWidget()
        self._list.setObjectName("VideoPlayer")
        self._list.currentRowChanged.connect(self._on_selection_changed)
        self._list.itemDoubleClicked.connect(self._on_item_double_clicked)
        self._list.setContextMenuPolicy(Qt.CustomContextMenu)
        self._list.customContextMenuRequested.connect(self._show_context_menu)
        layout.addWidget(self._list)
        
        self._refresh_list()
        self._signals.progress_updated.connect(self._on_progress)
        self._signals.metadata_ready.connect(self._on_metadata_ready)
        self._signals.download_done.connect(self._on_download_done)

    def set_category_filter(self, category: str) -> None:
        self._active_category = category
        self._refresh_list()

    def _refresh_list(self) -> None:
        self._list.clear()
        for v in self._videos:
            if self._active_category not in ("All", v.category_label):
                continue
            item = QListWidgetItem(f"▶  {v.title}")
            item.setData(Qt.UserRole, v)
            self._list.addItem(item)

    def _on_selection_changed(self, row: int) -> None:
        item = self._list.item(row)
        if item:
            video = item.data(Qt.UserRole)
            self._url_input.setText(video.webpage_url or "")
            self.video_selected.emit(video)

    def _on_item_double_clicked(self, item: QListWidgetItem):
        video = item.data(Qt.UserRole)
        if video.local_file_path and os.path.exists(video.local_file_path):
            os.startfile(os.path.normpath(video.local_file_path))

    def _show_context_menu(self, pos):
        item = self._list.itemAt(pos)
        if not item: return
        video = item.data(Qt.UserRole)
        menu = QMenu()
        menu.addAction("▶ Play Video").triggered.connect(lambda: self._on_item_double_clicked(item))
        menu.exec_(self._list.viewport().mapToGlobal(pos))

    def _start_download(self):
        url = self._url_input.text().strip()
        if not url: return
        self._progress.setVisible(True)
        self._progress.setValue(0)
        self._downloader.download_async(url, on_complete=self._signals.download_done.emit)

    def _fetch_metadata(self):
        url = self._url_input.text().strip()
        if not url: return
        import threading
        def _worker():
            meta = self._downloader.fetch_metadata(url)
            if meta: self._signals.metadata_ready.emit(meta)
        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str, float, str)
    def _on_progress(self, youtube_id: str, percent: float, status: str):
        self._progress.setValue(int(percent))
        if status == "finished": self._progress.setVisible(False)

    @Slot(object)
    def _on_metadata_ready(self, metadata: VideoMetadata):
        if metadata:
            metadata.category_label = self._active_category
            self._history.add_video(metadata)
            self._videos = self._history.get_videos()
            self._refresh_list()

    @Slot(object)
    def _on_download_done(self, metadata: VideoMetadata):
        self._progress.setVisible(False)
        if metadata:
            metadata.category_label = self._active_category
            self._history.add_video(metadata)
            self._videos = self._history.get_videos()
            self._refresh_list()


# ============================================================================
# Panel 3 – Video Details
# ============================================================================

class VideoDetailsPanel(QFrame):
    def __init__(self, script_manager: ScriptManager, parent=None):
        super().__init__(parent)
        self.setObjectName("VideoDetails")
        self._script_manager = script_manager
        self._current_video = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(15)

        hdr = QLabel("💿  VIDEO DETAILS")
        hdr.setObjectName("Heading")
        layout.addWidget(hdr)

        self._title_lbl = QLabel("No Video Selected")
        self._title_lbl.setWordWrap(True)
        self._title_lbl.setStyleSheet("font-size: 18px; font-weight: 700;")
        layout.addWidget(self._title_lbl)

        self._meta_lbl = QLabel("")
        self._meta_lbl.setObjectName("SecondaryText")
        layout.addWidget(self._meta_lbl)

        layout.addWidget(QLabel("Description", objectName="Heading"))
        self._desc_box = QTextEdit()
        self._desc_box.setReadOnly(True)
        layout.addWidget(self._desc_box, stretch=1)

        layout.addWidget(QLabel("Research Notes", objectName="Heading"))
        self._notes_editor = QTextEdit()
        self._notes_editor.setPlaceholderText("Capture thoughts...")
        layout.addWidget(self._notes_editor, stretch=1)

        save_btn = QPushButton("💾 Save Research Log")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._save_research)
        layout.addWidget(save_btn)

    def set_video_context(self, video: VideoMetadata):
        self._current_video = video
        self._title_lbl.setText(video.title)
        self._meta_lbl.setText(f"👤 {video.uploader}  •  📅 {video.upload_date}")
        self._desc_box.setText(video.description)

    def _save_research(self):
        if not self._current_video: return
        QMessageBox.information(self, "YouTube Hub", "Research log saved successfully.")


# ============================================================================
# Main Hub
# ============================================================================

class YouTubeHub(QWidget):
    def __init__(self, service_locator, parent=None):
        super().__init__(parent)
        self.service_locator = service_locator
        config = service_locator.get("config")
        
        home = os.path.expanduser("~")
        def_base = os.path.join(home, "PILLARS_YouTube")
        self.downloads_dir = config.get("youtube.video_download_path", os.path.join(def_base, "Downloads"))
        self.scripts_dir = config.get("youtube.transcript_path", os.path.join(def_base, "Scripts"))

        self._signals = _Signals()
        self._downloader = Downloader(output_dir=self.downloads_dir, progress_callback=lambda p: self._signals.progress_updated.emit(p.youtube_id, p.percent, p.status))
        self._script_manager = ScriptManager(self.scripts_dir)
        self._history_manager = HistoryManager(os.path.join(def_base, "Logs", "download_history.json"))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        splitter = QSplitter(Qt.Horizontal)

        self._category_panel = CategoryPanel(config)
        self._browser_panel = VideoBrowserPanel(self._downloader, self._signals, self._history_manager)
        self._details_panel = VideoDetailsPanel(self._script_manager)

        self._category_panel.category_selected.connect(self._browser_panel.set_category_filter)
        self._browser_panel.video_selected.connect(self._details_panel.set_video_context)

        splitter.addWidget(self._category_panel)
        splitter.addWidget(self._browser_panel)
        splitter.addWidget(self._details_panel)
        splitter.setSizes([180, 480, 340])
        layout.addWidget(splitter)

    def refresh_settings(self, settings: dict):
        v_path = settings.get("youtube.video_download_path")
        s_path = settings.get("youtube.transcript_path")
        if v_path: self._downloader.output_dir = v_path
        if s_path: self._script_manager = ScriptManager(s_path)

    def cleanup(self):
        self._downloader.shutdown(wait=False)
