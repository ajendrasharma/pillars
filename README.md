# PILLARS Platform v0.1.0 (Beta MVP)

> A modular personal productivity platform built with Python & PySide6. 
> PILLARS runs PARA file management, YouTube media research, and advanced DAG-based task planning as independent applications within a single native Windows desktop shell.

## 🚧 Project Status: MVP Development
PILLARS is currently in its Beta MVP phase. The architecture has been recently refactored to enforce a strict **Single Source of Truth** data model and a high-performance **Event Bus** for cross-app communication.

---

## 🌟 Core Application Suite

### 1. PARA (File Manager)
A 5-column organizational interface based on the PARA method (Inbox, Projects, Areas, Resources, Archives).
* **Workflow Integration:** Cross-drive drag-and-drop with a robust undo stack (`Ctrl+Z`).
* **Knowledge Conversion:** Built-in Markdown to Jupyter Notebook (`.ipynb`) transformation for rapid research-to-code transitions.

### 2. YouTube (Media Hub)
A centralized hub for research-driven media consumption.
* **Concurrent Downloads:** Powered by `yt-dlp` for high-speed video/audio retrieval.
* **Research Linking:** Organize and annotate videos, directly linking research scripts and metadata to local PARA directories.

### 3. Tasks (Advanced Project Planner)
A multi-view execution engine designed for complex, non-linear projects.
* **Agenda View:** A chronological timeline that groups tasks into "Overdue," "Today," and "Upcoming" blocks. It automatically rollups "Estimated Minutes" to help with daily capacity planning.
* **Dependency Graph View:** A native PySide6 2D canvas that visualizes projects as Directed Acyclic Graphs (DAGs). It uses topological sorting to show exactly which tasks are blocking your progress.
* **Kanban Board:** A categorical pipeline for tracking task status from "In Line" to "Done," featuring dynamic, content-aware task cards.
* **AI Project Import:** A specialized interface to ingest bulk project structures via AI-generated JSON. The system automatically handles UUID remapping and preserves complex dependency chains.

---

## ⚙️ System Architecture

* **Single Source of Truth:** All application states are persisted in centralized, versioned JSON databases. UI views are "dumb" consumers that re-render based on data signals.
* **Platform Event Bus:** A global pub/sub system allows decoupled communication between apps (e.g., updating the Task view when a file is moved in PARA).
* **AI-Native Design:** Built-in support for DAG-based task ingestion, allowing AI agents to plan complex projects that the platform then executes.
* **Logging & Resilience:** A comprehensive logging system with a global exception hook and `RotatingFileHandler` ensures all errors are captured with full tracebacks for easy debugging.

---

## 🚀 How to Run

This project uses `uv` for environment and dependency management. Ensure you have Python 3.12+ and `uv` installed.

1.  **Sync Environment:**
    ```bash
    uv sync
    ```

2.  **Launch Platform:**
    ```bash
    uv run python main.py
    ```

3.  **Debug Mode (Optional):**
    To view real-time logs in your terminal while running:
    ```cmd
    set PILLARS_DEBUG=1
    uv run python main.py
    ```

---

## 📄 License

Copyright (c) 2026 PILLARS Project Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.