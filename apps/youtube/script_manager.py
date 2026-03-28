from __future__ import annotations

import os
import json
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from apps.youtube.models.script_model import ResearchScript


class ScriptManager:
    """Persists :class:`ResearchScript` objects as individual Markdown files.

    Each script is written as ``<scripts_dir>/<uuid>.md``.  A lightweight
    index file (``index.json``) is maintained alongside the Markdown files so
    the app can list all scripts without reading every file.
    """

    def __init__(self, scripts_dir: str):
        self.scripts_dir = Path(scripts_dir)
        self.scripts_dir.mkdir(parents=True, exist_ok=True)
        self._index_path = self.scripts_dir / "index.json"
        self._index: dict[str, dict] = {}
        self._load_index()

    # ------------------------------------------------------------------
    # Index helpers
    # ------------------------------------------------------------------

    def _load_index(self) -> None:
        if self._index_path.is_file():
            try:
                self._index = json.loads(self._index_path.read_text(encoding="utf-8"))
            except Exception:
                self._index = {}

    def _save_index(self) -> None:
        self._index_path.write_text(
            json.dumps(self._index, indent=2), encoding="utf-8"
        )

    # ------------------------------------------------------------------
    # CRUD API
    # ------------------------------------------------------------------

    def save(self, script: ResearchScript) -> ResearchScript:
        """Persist *script* to disk and update the index.

        The Markdown file contains YAML frontmatter with Pydantic metadata
        (serialised via ``model_dump(mode='json')``) followed by the body.
        """
        script.updated_at = datetime.utcnow()
        file_path = self.scripts_dir / f"{script.id}.md"
        script.file_path = str(file_path)

        # Build frontmatter from model (exclude the large body field)
        meta = script.model_dump(mode="json", exclude={"body", "file_path"})
        frontmatter = json.dumps(meta, indent=2, default=str)
        md_content = f"---\n{frontmatter}\n---\n\n{script.body}"
        file_path.write_text(md_content, encoding="utf-8")

        # Update index
        self._index[str(script.id)] = {
            "title": script.title,
            "tags": script.tags,
            "updated_at": script.updated_at.isoformat(),
            "file_path": str(file_path),
        }
        self._save_index()
        return script

    def load(self, script_id: str) -> Optional[ResearchScript]:
        """Read and deserialise a script from its Markdown file."""
        entry = self._index.get(script_id)
        if not entry:
            return None
        file_path = Path(entry["file_path"])
        if not file_path.is_file():
            return None
        content = file_path.read_text(encoding="utf-8")
        # Parse YAML-ish frontmatter block (stored as JSON)
        try:
            _, fm_block, body = content.split("---\n", 2)
            meta = json.loads(fm_block)
            meta["body"] = body.lstrip("\n")
            meta["file_path"] = str(file_path)
            return ResearchScript.model_validate(meta)
        except Exception as exc:
            print(f"[ScriptManager] Failed to parse {file_path}: {exc}")
            return None

    def delete(self, script_id: str) -> bool:
        """Remove a script from disk and the index."""
        entry = self._index.pop(script_id, None)
        if not entry:
            return False
        fp = Path(entry["file_path"])
        if fp.is_file():
            fp.unlink()
        self._save_index()
        return True

    def list_scripts(self) -> List[dict]:
        """Return index entries (title, tags, updated_at) for all scripts."""
        return [{"id": k, **v} for k, v in self._index.items()]
