from __future__ import annotations

import logging

from flashcards.logging_setup import logger, setup_logging


def test_default_level_is_info():
    setup_logging()
    assert logger.level == logging.INFO


def test_verbose_enables_debug():
    setup_logging(verbose=True)
    assert logger.level == logging.DEBUG


def test_quiet_suppresses_info():
    setup_logging(quiet=True)
    assert logger.level == logging.WARNING


def test_config_level_respected():
    setup_logging(level="ERROR")
    assert logger.level == logging.ERROR


def test_log_file_receives_messages(tmp_path):
    log_path = tmp_path / "logs" / "fc.log"
    setup_logging(log_file=str(log_path))
    logger.info("hello from test")
    for handler in logger.handlers:
        handler.flush()
    assert "hello from test" in log_path.read_text(encoding="utf-8")
    # Reset handlers so the file handle doesn't leak into other tests.
    setup_logging()
