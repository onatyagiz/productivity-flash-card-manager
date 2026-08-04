"""Logging configuration: INFO to stderr by default, -v DEBUG, -q WARNING+,
plus an optional log file."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

FORMAT = "%(asctime)s %(levelname)s %(message)s"
DATEFMT = "%Y-%m-%d %H:%M:%S"

logger = logging.getLogger("flashcards")


def setup_logging(verbose: bool = False, quiet: bool = False,
                  level: str = "INFO", log_file: str = "") -> logging.Logger:
    if verbose:
        resolved = logging.DEBUG
    elif quiet:
        resolved = logging.WARNING
    else:
        resolved = getattr(logging, level.upper(), logging.INFO)

    logger.setLevel(resolved)
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter(FORMAT, datefmt=DATEFMT)

    stderr_handler = logging.StreamHandler(sys.stderr)
    stderr_handler.setFormatter(formatter)
    logger.addHandler(stderr_handler)

    if log_file:
        path = Path(log_file).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        # delay=True: open on first write, so commands that log nothing —
        # `flashcards logs --path`, for one — don't create an empty log file.
        file_handler = logging.FileHandler(path, encoding="utf-8", delay=True)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger
