from __future__ import annotations

import os
import concurrent.futures
from typing import Callable, Optional

import yt_dlp

from apps.youtube.models.video_model import VideoMetadata


class DownloadProgress:
    """Simple data-holder passed to the progress callback."""

    def __init__(self, youtube_id: str, percent: float, status: str):
        self.youtube_id = youtube_id
        self.percent = percent
        self.status = status  # 'downloading' | 'finished' | 'error'


class Downloader:
    """Manages concurrent video downloads using yt-dlp.

    Parameters
    ----------
    output_dir:
        Base directory where downloaded files are saved.
    max_workers:
        Thread-pool size for concurrent downloads.
    progress_callback:
        Optional callable receiving :class:`DownloadProgress` updates.
        Must be thread-safe (use Qt signals to forward to the UI thread).
    """

    def __init__(
        self,
        output_dir: str,
        max_workers: int = 3,
        progress_callback: Optional[Callable[[DownloadProgress], None]] = None,
    ):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self._max_workers = max_workers
        self._progress_callback = progress_callback
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=max_workers)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fetch_metadata(self, url: str) -> Optional[VideoMetadata]:
        """Extract metadata for *url* without downloading the media file.

        Returns a :class:`VideoMetadata` instance on success, or ``None`` if
        yt-dlp fails to extract information.
        """
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": False,
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                return self._info_to_model(info)
        except Exception as exc:
            print(f"[Downloader] metadata extraction failed for {url!r}: {exc}")
            return None

    def download_async(
        self,
        url: str,
        format_str: Optional[str] = None,
        on_complete: Optional[Callable[[VideoMetadata | None], None]] = None,
    ) -> concurrent.futures.Future:
        """Submit a download job to the thread-pool.

        Parameters
        ----------
        url:
            YouTube URL (video or playlist entry).
        format_str:
            yt-dlp format string (e.g. 'bestvideo[height<=1080]+bestaudio/best').
        on_complete:
            Optional callback invoked from the worker thread when the
            download finishes. Receives the resulting :class:`VideoMetadata`
            (or ``None`` on error).

        Returns
        -------
        concurrent.futures.Future
            Handle to the in-progress download.
        """
        future = self._executor.submit(self._download_one, url, format_str)
        if on_complete is not None:
            future.add_done_callback(lambda f: on_complete(f.result()))
        return future

    def shutdown(self, wait: bool = True) -> None:
        """Gracefully shut down the thread-pool."""
        self._executor.shutdown(wait=wait)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _hook(self, d: dict) -> None:
        """yt-dlp progress hook routed to ``self._progress_callback``."""
        if self._progress_callback is None:
            return
        youtube_id = d.get("info_dict", {}).get("id", "unknown")
        status = d.get("status", "unknown")
        downloaded = d.get("downloaded_bytes") or 0
        total = d.get("total_bytes") or d.get("total_bytes_estimate") or 1
        percent = min(100.0, (downloaded / total) * 100)
        self._progress_callback(DownloadProgress(youtube_id, percent, status))

    def _download_one(self, url: str, format_str: Optional[str] = None) -> Optional[VideoMetadata]:
        output_template = os.path.join(self.output_dir, "%(id)s.%(ext)s")
        
        # Default: 1080p video + best audio (preferring mp4/m4a)
        if not format_str:
            format_str = "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"
            
        ydl_opts = {
            "outtmpl": output_template,
            "quiet": True,
            "no_warnings": True,
            "format": format_str,
            "merge_output_format": "mp4" if "audio" in format_str and "video" in format_str else None,
            "progress_hooks": [self._hook],
        }
        
        # Audio-only post-processing if requested
        if format_str == "bestaudio/best":
            ydl_opts["postprocessors"] = [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }]
            ydl_opts["merge_output_format"] = None
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                metadata = self._info_to_model(info)
                # Resolve the actual file path
                ext = info.get("ext", "mp4")
                yid = info.get("id", "")
                file_path = os.path.join(self.output_dir, f"{yid}.{ext}")
                if os.path.exists(file_path):
                    metadata.local_file_path = file_path
                return metadata
        except Exception as exc:
            print(f"[Downloader] download failed for {url!r}: {exc}")
            return None

    @staticmethod
    def _info_to_model(info: dict) -> VideoMetadata:
        """Map a yt-dlp info dict to a :class:`VideoMetadata` instance."""
        return VideoMetadata(
            youtube_id=info.get("id", ""),
            title=info.get("title", ""),
            uploader=info.get("uploader"),
            channel_id=info.get("channel_id"),
            description=info.get("description"),
            duration=info.get("duration"),
            view_count=info.get("view_count"),
            like_count=info.get("like_count"),
            upload_date=info.get("upload_date"),
            webpage_url=info.get("webpage_url"),
            thumbnail=info.get("thumbnail"),
            tags=info.get("tags") or [],
            categories=info.get("categories") or [],
        )
