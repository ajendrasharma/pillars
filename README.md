# PILLARS Platform v0.1.0 (Beta MVP)

> A modular personal productivity platform built with Python & PySide6. 
> Runs PARA file management, YouTube media hub, and task planning as independent plugin apps inside a single native Windows desktop shell.

## 🚧 Project Status: MVP Development
This is the **v0.1.0 Beta** release. The platform is currently in active development and testing for its first Minimum Viable Product (MVP). Features, APIs, and configurations are subject to change as core components are finalized.

## 🌟 Core Features

PILLARS acts as a host container (Platform Shell) that seamlessly manages and switches between isolated micro-applications:

* **PARA (File Manager):** A 5-column file manager based on the PARA method (Inbox, Projects, Areas, Resources, Archives). It features cross-drive drag-and-drop, an undo stack (Ctrl+Z) for file operations, and built-in Markdown to Jupyter Notebook (`.ipynb`) conversion.
* **YouTube (Media Hub):** A centralized hub to search, download, organize, and annotate YouTube videos for research. Powered by `yt-dlp` for concurrent downloads, it allows you to link video research scripts directly to your local files.
* **Tasks (Project Planner):** A project management dashboard combining a 4-lane Kanban board with a calendar. Tasks can be deeply linked to live files and folders managed by the PARA app.

## ⚙️ System Architecture

* **Plugin System:** Apps are isolated Python modules that register themselves with the platform via an App Registry and implement a strict `BaseApp` interface.
* **Event Bus:** A platform-wide pub/sub signal bus handles cross-app communication (e.g., the PARA app notifying the Tasks app when a linked file is moved) ensuring apps remain decoupled.
* **Theme Engine:** A dynamic design token system utilizing JSON files (Dark Neon and Light themes) injected into Qt Style Sheets (QSS) for instant UI rendering.
* **Local JSON Persistence:** All configurations and task databases are stored locally in versioned JSON files.

---

## 🚀 Quick Start (Development)

This project uses `uv` for lightning-fast dependency and environment management.

### Prerequisites
* **OS:** Windows 11.
* **Python:** Version 3.12 or later.
* **uv:** Install via PowerShell: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`

### Installation & Launch

1.  **Clone the repository:**
```bash
git clone https://github.com/your-org/pillars.git
cd pillars
```

2.  **Sync dependencies & create the environment:**
```bash
uv sync
```
*(This automatically creates the `.venv` and installs all core and dev dependencies defined in `pyproject.toml`)*

3.  **Launch the platform:**
```bash
uv run python main.py
```

> **Note on First Launch:** The Setup Wizard will open automatically to help you map or create your five PARA folders (defaulting to `~/Documents/PARA/`).

---

## 🛠️ Development Workflow

### Debug Logging
To enable rich-formatted logs in the console alongside the rotating file logs in the `logs/` directory:
```cmd
set PILLARS_DEBUG=1
uv run python main.py
```

### Building the Windows Installer
PILLARS is compiled into a standalone Windows `.exe` using PyInstaller.

1.  **Build the standalone executable:**
```bash
uv run pyinstaller installer/build_exe.spec --clean --noconfirm
```
2.  **Create the `.exe`/`.msi` installer:**
Compile the `installer/setup.iss` script using Inno Setup 6.x.

---

## 🧩 Adding a New App

PILLARS is designed to be extensible. To add a new app:
1.  Create a new directory under `apps/` for your application module.
2.  Implement the abstract `BaseApp` interface inside your new `app.py`.
3.  Add your app's specific design tokens to both `themes/tokens/dark_neon.json` and `light.json`.
4.  The platform's `PluginLoader` will automatically discover and mount your app on the next launch.

## 📄 License
This project is licensed under the MIT License.