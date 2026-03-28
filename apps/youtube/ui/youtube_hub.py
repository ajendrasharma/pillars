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
from apps.youtube.ui.youtube_settings_dialog import YouTubeSettingsDialog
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

    category_selected = Signal(str)   # category label string

    _DEFAULTS = ["All", "Uncategorised", "Tutorials", "Research", "Music", "Podcasts", "Misc"]

    def __init__(self, config_manager, parent=None):
        super().__init__(parent)
        self.setObjectName("CategoryPanel")
        self.setFixedWidth(180)
        self._config = config_manager
        
        # Load from config or fall back to defaults
        self._categories = self._config.get("youtube.categories", self._DEFAULTS)
        if "All" not in self._categories:
            self._categories.insert(0, "All")
            
        self.setStyleSheet("""
            #CategoryPanel {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #0e0e1a, stop:1 #121220);
                border-right: 1px solid #2c2c36;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 12, 8, 12)

        header = QLabel("📂  CATEGORIES")
        header.setStyleSheet("color: #00f0ff; font-weight: 700; font-size: 11px; letter-spacing: 1px;")
        layout.addWidget(header)

        self._list = QListWidget()
        self._list.setStyleSheet("""
            QListWidget { background: transparent; border: none; outline: none; }
            QListWidget::item {
                padding: 8px 10px;
                border-radius: 6px;
                color: #a0a0a0;
                font-size: 13px;
            }
            QListWidget::item:selected,
            QListWidget::item:hover {
                background: #1c1c2c;
                color: #e0e0e0;
            }
            QListWidget::item:selected {
                border-left: 3px solid #00f0ff;
            }
        """)
        for label in self._categories:
            self._list.addItem(label)
        self._list.setCurrentRow(0)
        self._list.currentTextChanged.connect(self.category_selected)
        layout.addWidget(self._list)

        add_btn = QPushButton("＋  New Category")
        add_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: 1px dashed #2c2c36;
                border-radius: 6px;
                color: #58a6ff;
                padding: 6px;
                font-size: 12px;
            }
            QPushButton:hover { background: #1c1c2c; }
        """)
        add_btn.clicked.connect(self._add_category)
        layout.addWidget(add_btn)

    def _add_category(self):
        text, ok = QInputDialog.getText(self, "New Category", "Category name:")
        if ok and text.strip():
            name = text.strip()
            if name not in self._categories:
                self._categories.append(name)
                self._list.addItem(name)
                # Persist to config
                self._config.set("youtube.categories", self._categories)
                self._config.save()

    @property
    def current_category(self) -> str:
        item = self._list.currentItem()
        return item.text() if item else "All"


# ============================================================================
# Panel 2 – Video Browser
# ============================================================================

class VideoBrowserPanel(QFrame):
    """Centre panel: URL entry, download controls, and video list."""

    video_selected = Signal(object)  # VideoMetadata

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

        # --- Header ---
        hdr = QLabel("🎬  VIDEO BROWSER")
        hdr.setStyleSheet("color: #00f0ff; font-weight: 700; font-size: 11px; letter-spacing: 1px;")
        layout.addWidget(hdr)

        # --- URL input (Full Width) ---
        self._url_input = QLineEdit()
        self._url_input.setPlaceholderText("Paste YouTube URL or search query…")
        self._url_input.setStyleSheet("""
            QLineEdit {
                background: #1a1a2a;
                border: 1px solid #2c2c36;
                border-radius: 6px;
                padding: 10px 14px;
                color: #e0e0e0;
                font-size: 13px;
            }
            QLineEdit:focus { border: 1px solid #00f0ff; }
        """)
        self._url_input.returnPressed.connect(self._start_download)
        layout.addWidget(self._url_input)

        # --- Button row ---
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        
        dl_btn = QPushButton("⬇ Download")
        dl_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #00f0ff, stop:1 #7000ff);
                border: none;
                border-radius: 6px;
                color: #000;
                font-weight: 700;
                font-size: 13px;
                padding: 10px 20px;
            }
            QPushButton:hover { opacity: 0.85; }
        """)
        dl_btn.clicked.connect(self._start_download)
        btn_row.addWidget(dl_btn)

        meta_btn = QPushButton("🔍 Fetch Info")
        meta_btn.setStyleSheet("""
            QPushButton {
                background: #1c1c2c;
                border: 1px solid #2c2c36;
                border-radius: 6px;
                color: #58a6ff;
                font-size: 13px;
                padding: 10px 16px;
            }
            QPushButton:hover { border-color: #00f0ff; }
        """)
        meta_btn.clicked.connect(self._fetch_metadata)
        btn_row.addWidget(meta_btn)
        
        # --- Quality Selector ---
        self._quality_combo = QComboBox()
        self._quality_combo.addItems([
            "Full HD (1080p)", 
            "HD (720p)", 
            "Audio Only (MP3)"
        ])
        self._quality_combo.setStyleSheet("""
            QComboBox {
                background: #1a1a2a;
                border: 1px solid #2c2c36;
                border-radius: 6px;
                padding: 8px 12px;
                color: #e0e0e0;
                font-size: 11px;
                min-width: 130px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox::down-arrow { image: none; border-left: 5px solid transparent; 
                                    border-right: 5px solid transparent; border-top: 5px solid #00f0ff; 
                                    margin-right: 10px; }
            QComboBox QAbstractItemView { background: #1a1a2a; color: #e0e0e0; border: 1px solid #2c2c36; }
        """)
        btn_row.addWidget(self._quality_combo)
        btn_row.addStretch()
        
        layout.addLayout(btn_row)

        # --- Progress bar ---
        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._progress.setVisible(False)
        self._progress.setStyleSheet("""
            QProgressBar { background: #1a1a2a; border: none; border-radius: 4px; height: 6px; }
            QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 #00f0ff, stop:1 #7000ff); border-radius: 4px; }
        """)
        layout.addWidget(self._progress)

        # --- Video list ---
        self._list = QListWidget()
        self._list.setStyleSheet("""
            QListWidget { background: #0e0e1a; border: 1px solid #2c2c36;
                          border-radius: 8px; outline: none; padding: 4px; }
            QListWidget::item { padding: 10px 12px; border-radius: 6px;
                                color: #c0c0c0; font-size: 13px; }
            QListWidget::item:selected { background: #1c1c2c; color: #e0e0e0;
                                         border-left: 3px solid #00f0ff; }
            QListWidget::item:hover { background: #14141f; }
        """)
        self._list.currentRowChanged.connect(self._on_selection_changed)
        self._list.itemDoubleClicked.connect(self._on_item_double_clicked)
        self._list.setContextMenuPolicy(Qt.CustomContextMenu)
        self._list.customContextMenuRequested.connect(self._show_context_menu)
        layout.addWidget(self._list)
        
        self._refresh_list()

        # Connect signals from worker threads
        self._signals.progress_updated.connect(self._on_progress)
        self._signals.metadata_ready.connect(self._on_metadata_ready)
        self._signals.download_done.connect(self._on_download_done)

    # ------------------------------------------------------------------
    def set_category_filter(self, category: str) -> None:
        self._active_category = category
        self._refresh_list()

    def add_video(self, metadata: VideoMetadata) -> None:
        self._videos.append(metadata)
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
            try:
                os.startfile(os.path.normpath(video.local_file_path))
            except Exception as e:
                QMessageBox.warning(self, "Playback Error", f"Could not play video: {e}")
        else:
            QMessageBox.information(self, "YouTube Hub", "Downladed file not found. Please download it first.")

    def _show_context_menu(self, pos):
        item = self._list.itemAt(pos)
        if not item:
            return
            
        video = item.data(Qt.UserRole)
        menu = QMenu()
        
        play_act = menu.addAction("▶  Play Video")
        play_act.setEnabled(bool(video.local_file_path and os.path.exists(video.local_file_path)))
        play_act.triggered.connect(lambda: self._on_item_double_clicked(item))
        
        open_act = menu.addAction("📂 Open File Location")
        open_act.setEnabled(bool(video.local_file_path and os.path.exists(video.local_file_path)))
        open_act.triggered.connect(lambda: self._open_file_location(video))
        
        menu.addSeparator()
        
        cat_menu = menu.addMenu("📁 Assign Category")
        categories = ["Tutorials", "Research", "Music", "Podcasts", "Misc", "Uncategorised"]
        for cat in categories:
            act = cat_menu.addAction(cat)
            act.triggered.connect(lambda checked=False, c=cat, v=video: self._update_video_category(v, c))
            
        menu.exec_(self._list.viewport().mapToGlobal(pos))

    def _open_file_location(self, video: VideoMetadata):
        if video.local_file_path and os.path.exists(video.local_file_path):
            path = os.path.normpath(video.local_file_path)
            # Cross-platform open-and-select or just open directory
            if os.name == 'nt':
                subprocess.run(['explorer', '/select,', path])
            else:
                # Fallback for other OS
                os.startfile(os.path.dirname(path))
        else:
            QMessageBox.information(self, "YouTube Hub", "File not found on disk.")

    def _update_video_category(self, video: VideoMetadata, category: str):
        self._history.update_video_category(video.youtube_id, category)
        self._refresh_list()
        # Optionally notify user
        print(f"[YouTube] Updated {video.title} -> {category}")

    def _start_download(self):
        url = self._url_input.text().strip()
        if not url:
            return
            
        from core.service_locator import ServiceLocator
        logger = ServiceLocator.get("logger")
        if logger:
            logger.log_action("youtube", "DOWNLOAD_START", {"url": url, "quality": self._quality_combo.currentText()})

        self._progress.setVisible(True)
        self._progress.setValue(0)
        
        # Map choice to yt-dlp format string
        choice = self._quality_combo.currentText()
        if "1080p" in choice:
            fmt = "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"
        elif "720p" in choice:
            fmt = "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"
        elif "Audio" in choice:
            fmt = "bestaudio/best"
        else:
            fmt = None
            
        self._downloader.download_async(url, format_str=fmt, on_complete=self._signals.download_done.emit)

    def _fetch_metadata(self):
        url = self._url_input.text().strip()
        if not url:
            return
        import threading
        def _worker():
            meta = self._downloader.fetch_metadata(url)
            if meta:
                self._signals.metadata_ready.emit(meta)
        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str, float, str)
    def _on_progress(self, youtube_id: str, percent: float, status: str):
        self._progress.setValue(int(percent))
        if status == "finished":
            self._progress.setVisible(False)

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
            from core.service_locator import ServiceLocator
            logger = ServiceLocator.get("logger")
            if logger:
                logger.log_action("youtube", "DOWNLOAD_SUCCESS", {"title": metadata.title, "path": metadata.local_file_path})
                
            metadata.category_label = self._active_category
            self._history.add_video(metadata)
            self._videos = self._history.get_videos()
            self._refresh_list()


# ============================================================================
# Panel 3 – Video Details & Research
# ============================================================================

class VideoDetailsPanel(QFrame):
    """Right panel: Show full video metadata and related research actions."""

    def __init__(self, script_manager: ScriptManager, parent=None):
        super().__init__(parent)
        self.setObjectName("VideoDetails")
        self._script_manager = script_manager
        self._current_video: VideoMetadata | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(15)

        # Header
        hdr = QLabel("💿  VIDEO DETAILS")
        hdr.setStyleSheet("color: #00f0ff; font-weight: 700; font-size: 11px; letter-spacing: 1px;")
        layout.addWidget(hdr)

        # Title
        self._title_lbl = QLabel("No Video Selected")
        self._title_lbl.setWordWrap(True)
        self._title_lbl.setStyleSheet("color: #ffffff; font-size: 18px; font-weight: 700;")
        layout.addWidget(self._title_lbl)

        # Meta row
        self._meta_lbl = QLabel("")
        self._meta_lbl.setStyleSheet("color: #a0a0a0; font-size: 12px;")
        layout.addWidget(self._meta_lbl)

        # Description
        desc_hdr = QLabel("Description")
        desc_hdr.setStyleSheet("color: #58a6ff; font-size: 11px; font-weight: 700; margin-top: 10px;")
        layout.addWidget(desc_hdr)

        self._desc_box = QTextEdit()
        self._desc_box.setReadOnly(True)
        self._desc_box.setStyleSheet("""
            QTextEdit {
                background: #11111a;
                border: 1px solid #2c2c36;
                border-radius: 8px;
                padding: 10px;
                color: #c0c0c0;
                font-size: 12px;
                line-height: 1.5;
            }
        """)
        layout.addWidget(self._desc_box, stretch=1)

        # Research Notes Integration
        notes_hdr = QLabel("Research Notes")
        notes_hdr.setStyleSheet("color: #58a6ff; font-size: 11px; font-weight: 700; margin-top: 10px;")
        layout.addWidget(notes_hdr)

        self._notes_editor = QTextEdit()
        self._notes_editor.setPlaceholderText("Capture thoughts or quotes for this video…")
        self._notes_editor.setStyleSheet("""
            QTextEdit {
                background: #0e0e1a;
                border: 1px solid #2c2c36;
                border-radius: 8px;
                padding: 10px;
                color: #d0d0d0;
                font-family: 'Consolas', 'Fira Code', monospace;
                font-size: 13px;
            }
        """)
        layout.addWidget(self._notes_editor, stretch=1)

        save_btn = QPushButton("💾 Save Research Log")
        save_btn.setStyleSheet("""
            QPushButton { background: #00f0ff; border: none; border-radius: 6px;
                          color: #000; font-weight: 700; font-size: 12px; padding: 10px; }
            QPushButton:hover { background: #00c8dc; }
        """)
        save_btn.clicked.connect(self._save_research)
        layout.addWidget(save_btn)

    def set_video_context(self, video: VideoMetadata):
        self._current_video = video
        self._title_lbl.setText(video.title)
        uploader = video.uploader or "Unknown Channel"
        duration = f"{video.duration_seconds // 60}m {video.duration_seconds % 60}s" if video.duration_seconds else "N/A"
        date = video.upload_date or "Unknown Date"
        self._meta_lbl.setText(f"👤 {uploader}  •  ⏱ {duration}  •  📅 {date}")
        self._desc_box.setText(video.description or "No description available.")
        
        # Load existing notes if any (simplified for ahora)
        self._notes_editor.clear()

    def _save_research(self):
        if not self._current_video:
            return
        # Simple saving logic using script manager as the backend
        title = f"Research - {self._current_video.title[:50]}"
        script = ResearchScript(title=title, body=self._notes_editor.toPlainText())
        script.video_ids.append(self._current_video.youtube_id)
        if self._current_video.webpage_url:
            script.youtube_urls.append(self._current_video.webpage_url)
        self._script_manager.save(script)
        
        QMessageBox.information(self, "YouTube Hub", "Research log saved successfully.")


# ============================================================================
# Hub composite widget
# ============================================================================

from apps.youtube.services.history_manager import HistoryManager
class YouTubeHub(QWidget):
    """The main 3-panel composite for the YouTube Media Hub app."""

    def __init__(self, service_locator, parent=None):
        super().__init__(parent)
        self.service_locator = service_locator
        self._config_manager = service_locator.get("config")

        # Resolve paths from configuration
        home = os.path.expanduser("~")
        def_base = os.path.join(home, "PILLARS_YouTube")
        
        self.downloads_dir = self._config_manager.get("youtube.video_download_path", os.path.join(def_base, "Downloads"))
        self.scripts_dir = self._config_manager.get("youtube.transcript_path", os.path.join(def_base, "Scripts"))

        # Services
        self._signals = _Signals()
        self._downloader = Downloader(
            output_dir=self.downloads_dir,
            max_workers=3,
            progress_callback=lambda p: self._signals.progress_updated.emit(
                p.youtube_id, p.percent, p.status
            ),
        )
        self._script_manager = ScriptManager(self.scripts_dir)
        
        # History
        history_file = os.path.join(def_base, "Logs", "download_history.json")
        self._history_manager = HistoryManager(history_file)

        # Main Layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 1. Main content Splitter (Toolbar is now in Shell Header)
        splitter = QSplitter(Qt.Horizontal)

        self._category_panel = CategoryPanel(self._config_manager)
        self._browser_panel = VideoBrowserPanel(self._downloader, self._signals, self._history_manager)
        self._details_panel = VideoDetailsPanel(self._script_manager)

        splitter.addWidget(self._category_panel)
        splitter.addWidget(self._browser_panel)
        splitter.addWidget(self._details_panel)
        splitter.setSizes([180, 480, 340])

        layout.addWidget(splitter, stretch=1)
        
    def get_settings_button(self) -> QPushButton:
        btn = QPushButton("⚙ Configure Paths")
        btn.setStyleSheet("""
            QPushButton { background: #1a1a2a; border: 1px solid #2c2c36;
                          border-radius: 6px; color: #e0e0e0; font-size: 11px; padding: 6px 14px; }
            QPushButton:hover { background: #1c1c2c; border-color: #00f0ff; }
        """)
        btn.clicked.connect(self.open_settings)
        return btn

        # Wire cross-panel signals
        self._category_panel.category_selected.connect(self._browser_panel.set_category_filter)
        self._browser_panel.video_selected.connect(self._details_panel.set_video_context)

    def open_settings(self):
        dialog = YouTubeSettingsDialog(self._config_manager, self.window() or self)
        if dialog.exec() == QDialog.Accepted:
            # Reload paths and swap service targets
            home = os.path.expanduser("~")
            def_base = os.path.join(home, "PILLARS_YouTube")
            
            self.downloads_dir = self._config_manager.get("youtube.video_download_path", os.path.join(def_base, "Downloads"))
            self.scripts_dir = self._config_manager.get("youtube.transcript_path", os.path.join(def_base, "Scripts"))
            
            # Hot-swap downloader directory
            self._downloader.output_dir = self.downloads_dir
            
            # Hot-swap script manager (and its panels)
            new_manager = ScriptManager(self.scripts_dir)
            self._script_manager = new_manager
            # Internal swap for panels
            self._script_panel._script_manager = new_manager
            self._script_panel._refresh_scripts_list()
            
            # Notification feedback
            bus = self.service_locator.get("bus")
            bus.publish("status_message", {"message": "YouTube Hub: Paths Updated", "timeout": 3000})

    def cleanup(self) -> None:
        self._downloader.shutdown(wait=False)
