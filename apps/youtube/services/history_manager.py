import json
import os
from typing import List
from pydantic import TypeAdapter
from apps.youtube.models.video_model import VideoMetadata

class HistoryManager:
    def __init__(self, history_file: str):
        self.history_file = history_file
        self._videos: List[VideoMetadata] = []
        self._load()

    def _load(self):
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    adapter = TypeAdapter(List[VideoMetadata])
                    self._videos = adapter.validate_python(data)
            except Exception as e:
                print(f"[YouTube] Failed to load history: {e}")
                self._videos = []
        else:
            self._videos = []

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.history_file), exist_ok=True)
            with open(self.history_file, "w", encoding="utf-8") as f:
                data = [v.model_dump(mode='json') for v in self._videos]
                json.dump(data, f, indent=4)
        except Exception as e:
            print(f"[YouTube] Failed to save history: {e}")

    def add_video(self, video: VideoMetadata):
        # Update if exists (by youtube_id) or append
        for i, v in enumerate(self._videos):
            if v.youtube_id == video.youtube_id:
                self._videos[i] = video
                self.save()
                return
        self._videos.append(video)
        self.save()

    def get_videos(self) -> List[VideoMetadata]:
        return self._videos

    def update_video_category(self, youtube_id: str, category: str):
        for v in self._videos:
            if v.youtube_id == youtube_id:
                v.category_label = category
                self.save()
                return
