"""
core/logging_config.py
----------------------
Centralised logging bootstrap for the PILLARS platform.

Call ``setup_logging()`` once at the very top of ``main.py`` (before anything
else is imported) to configure the root logger with:
  - A ``RotatingFileHandler`` → logs/pillars_app.log (5 MB, 3 backups)
  - A ``StreamHandler``        → sys.stdout (for IDE / terminal debugging)

All modules across the platform should obtain their logger via::

    import logging
    logger = logging.getLogger(__name__)
"""

from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler


# Public name so callers can ``from core.logging_config import APP_LOGGER_NAME``
APP_LOGGER_NAME = "pillars"

_LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def setup_logging(
    log_dir: str | None = None,
    log_level: int = logging.DEBUG,
    max_bytes: int = 5 * 1024 * 1024,   # 5 MB
    backup_count: int = 3,
) -> logging.Logger:
    """Configure and return the root ``pillars`` application logger.

    Parameters
    ----------
    log_dir:
        Directory where ``pillars_app.log`` is written.  Defaults to a
        ``logs/`` folder next to ``main.py``.
    log_level:
        Minimum level captured by *all* handlers.  Defaults to ``DEBUG``.
    max_bytes:
        Maximum size of a single log file before rotation.
    backup_count:
        Number of rotated backups to retain.

    Returns
    -------
    logging.Logger
        The configured ``pillars`` logger.
    """
    if log_dir is None:
        # Resolve relative to the workspace root (two levels up from this file)
        log_dir = os.path.join(os.path.dirname(__file__), "..", "logs")
    log_dir = os.path.abspath(log_dir)
    os.makedirs(log_dir, exist_ok=True)

    log_path = os.path.join(log_dir, "pillars_app.log")

    formatter = logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT)

    # --- Rotating file handler -------------------------------------------
    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)

    # --- Stream handler (stdout for IDE / terminal) ----------------------
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setLevel(logging.DEBUG)
    stream_handler.setFormatter(formatter)

    # --- Root "pillars" logger -------------------------------------------
    logger = logging.getLogger(APP_LOGGER_NAME)
    logger.setLevel(log_level)

    # Avoid adding duplicate handlers on repeated calls (e.g., in tests)
    if not logger.handlers:
        logger.addHandler(file_handler)
        logger.addHandler(stream_handler)

    # Suppress noisy libraries
    logging.getLogger("PySide6").setLevel(logging.WARNING)

    logger.info("=" * 60)
    logger.info("PILLARS Platform logging initialised → %s", log_path)
    logger.info("=" * 60)

    return logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the 'pillars' namespace.

    Usage::

        from core.logging_config import get_logger
        logger = get_logger(__name__)
    """
    return logging.getLogger(f"{APP_LOGGER_NAME}.{name}")
