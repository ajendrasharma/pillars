# PILLARS Platform v0.1.0 (Beta MVP)

> A modular personal productivity platform built with Python & PySide6. 
> PILLARS runs PARA file management, YouTube media research, and advanced DAG-based task planning as independent applications within a single native Windows desktop shell.

---

## 🌟 Core Application Suite

### 1. PARA Explorer (File Manager)
A 6-column organizational interface based on the PARA method, extended for modern workflows.
* **Pillar Structure:** Organizes data into Downloads, Inbox, Projects, Areas, Resources, and Archives.
* **Workflow Integration:** Features a centralized `FileOperationsService` providing cross-drive moving, copying, and renaming with a `QUndoStack` for reversible actions (Note: Deletions via `send2trash` are currently non-undoable).
* **Knowledge Conversion:** Built-in Markdown (`.md`) to Jupyter Notebook (`.ipynb`) transformation and vice-versa for rapid research-to-code transitions.
* **Real-time Monitoring:** Integrated `FileWatcherService` to ensure UI views stay in sync with the local file system.

### 2. YouTube Hub (Media Research)
A centralized hub for research-driven media consumption and metadata management.
* **Concurrent Downloads:** High-speed video and audio retrieval powered by `yt-dlp` using a thread-pool executor.
* **Metadata Extraction:** Automatically fetches video details (uploader, duration, tags, and thumbnails) without requiring a full download.
* **Research Linking:** Supports organizing media and refreshing app-specific settings via the platform event bus.

### 3. Tasks (Advanced Project Planner)
A multi-view execution engine designed for complex, non-linear projects and daily capacity planning.
* **Agenda View:** A chronological timeline for "Overdue," "Today," and "Upcoming" tasks that automatically rolls up estimated durations.
* **Dependency Graph View:** A custom PySide6 2D canvas that visualizes projects as Directed Acyclic Graphs (DAGs). It uses topological sorting to highlight blockers and supports interactive panning and zooming.
* **Kanban Board:** A categorical pipeline for tracking task status from "In Line" to "Done."
* **Calendar & Diary:** A dual-pane view for date-based planning and an automated JSONL "Diary" that audits every task creation, update, and deletion.

---

## ⚙️ System Architecture

* **Single Source of Truth:** All application states are persisted in versioned JSON databases (e.g., `tasks.json`) with atomic write operations to prevent data corruption.
* **Platform Event Bus:** A global pub/sub system for decoupled communication, such as jumping to a specific file in PARA when triggered from a task link.
* **Service Locator:** A centralized registry for global services including the Event Bus, Config Manager, Theme Manager, and Activity Logger.
* **Dynamic App Registry:** Automatically discovers and loads independent plugins from the `apps/` directory at runtime.
* **Logging & Resilience:** Comprehensive logging using a `RotatingFileHandler` and a global `sys.excepthook` that captures crashes into a user-facing diagnostic dialog.

---

## 🚀 How to Run

This project requires **Python 3.13+** and uses `uv` for high-performance dependency management.

1.  **Sync Environment:**
```bash
uv sync
```

2.  **Launch Platform:**
```bash
uv run python main.py
```

3.  **Debug Mode:**
    To view real-time logs in your terminal while running:
```cmd
# Windows
set PILLARS_DEBUG=1
uv run python main.py
```

---

## 📄 License

Copyright (c) 2026 PILLARS Project Contributors. Distributed under the MIT License.