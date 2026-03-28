# -*- mode: python ; coding: utf-8 -*-
#
# PILLARS Platform – PyInstaller build spec
#
# Usage (from project root):
#   uv run pyinstaller installer/build_exe.spec --clean --noconfirm
#
# The resulting one-folder bundle is placed in dist/PILLARS/.

import sys
from pathlib import Path

# ─── Project root (one level above the installer/ directory) ───────────────
ROOT = Path(SPECPATH).parent

block_cipher = None

# ─── Hidden imports ────────────────────────────────────────────────────────
#
# PyInstaller cannot always detect dynamic imports.  The three primary
# sources of hidden imports in PILLARS are:
#   1. pydantic        – v2 uses compiled Rust extensions + dynamic validators
#   2. yt-dlp          – loads extractors lazily from its own plugin system
#   3. watchdog        – platform-specific backends selected at runtime

hidden_imports = [
    # ── pydantic v2 ────────────────────────────────────────────────────────
    "pydantic",
    "pydantic.v1",
    "pydantic_core",
    "pydantic_core._pydantic_core",
    "pydantic.deprecated",
    "pydantic.deprecated.tools",
    "pydantic.networks",
    "pydantic.types",
    "pydantic.functional_validators",
    "pydantic.functional_serializers",
    "pydantic_settings",
    # ── yt-dlp ─────────────────────────────────────────────────────────────
    "yt_dlp",
    "yt_dlp.extractor",
    "yt_dlp.extractor.youtube",
    "yt_dlp.postprocessor",
    "yt_dlp.downloader",
    "yt_dlp.utils",
    # ── watchdog ───────────────────────────────────────────────────────────
    "watchdog",
    "watchdog.observers",
    "watchdog.observers.winapi",    # Windows-specific backend
    "watchdog.events",
    # ── nbformat / nbconvert (PARA converters) ────────────────────────────
    "nbformat",
    "nbconvert",
    # ── PySide6 ────────────────────────────────────────────────────────────
    "PySide6.QtCore",
    "PySide6.QtGui",
    "PySide6.QtWidgets",
    "PySide6.QtNetwork",
    # ── Win32 / WinShell ───────────────────────────────────────────────────
    "win32api",
    "win32con",
    "win32file",
    "winshell",
    "pywintypes",
    "send2trash",
    # ── Misc ───────────────────────────────────────────────────────────────
    "icalendar",
    "mistune",
    "PIL",
    "PIL.Image",
    "concurrent.futures",
]

# ─── Data / assets to bundle ───────────────────────────────────────────────
added_files = [
    (str(ROOT / "assets"),     "assets"),
    (str(ROOT / "themes"),     "themes"),
    (str(ROOT / "config"),     "config"),
]

# ─── Analysis ──────────────────────────────────────────────────────────────
a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=added_files,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "scipy", "numpy", "pandas"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# ─── PYZ archive ───────────────────────────────────────────────────────────
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# ─── EXE ───────────────────────────────────────────────────────────────────
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PILLARS",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,               # GUI-only: no console window
    icon=str(ROOT / "assets" / "app_icon.ico") if (ROOT / "assets" / "app_icon.ico").exists() else None,
)

# ─── One-folder COLLECT ────────────────────────────────────────────────────
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="PILLARS",
)
