"""Logging setup shared by the CLI and Airflow tasks."""

from __future__ import annotations

import logging
import os

_FORMAT = "%(asctime)s %(levelname)s %(name)s - %(message)s"


def get_logger(name: str) -> logging.Logger:
    root = logging.getLogger()
    if not root.handlers:  # Airflow configures its own handlers; don't add a duplicate.
        logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format=_FORMAT)
    return logging.getLogger(name)
