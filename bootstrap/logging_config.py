"""
Centralized logging setup.

Replaces scattered `print()` calls with a single, level-aware,
timestamped logger. Level is controlled by the `LOG_LEVEL` env var
(defaults to `INFO`). Format is single-line so it stays readable in
container log aggregators.
"""

import logging
import os
import sys

DEFAULT_LEVEL = "INFO"
_FORMAT = "%(asctime)s %(levelname)-7s [%(name)s] %(message)s"
_DATEFMT = "%Y-%m-%dT%H:%M:%S"

_configured = False


def setup_logging() -> None:
    global _configured
    if _configured:
        return
    level_name = os.getenv("LOG_LEVEL", DEFAULT_LEVEL).upper()
    level = getattr(logging, level_name, logging.INFO)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(fmt=_FORMAT, datefmt=_DATEFMT))

    root = logging.getLogger()
    for h in list(root.handlers):
        root.removeHandler(h)
    root.addHandler(handler)
    root.setLevel(level)

    for noisy in ("apscheduler.scheduler", "apscheduler.executors.default", "watchfiles", "httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    _configured = True


def get_logger(name: str) -> logging.Logger:
    setup_logging()
    return logging.getLogger(name)
