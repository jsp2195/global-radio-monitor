"""Structured logging utilities."""
from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

from config import config


class JsonFormatter(logging.Formatter):
    """Format log records as JSON lines."""

    def format(self, record: logging.LogRecord) -> str:
        """Convert a log record into JSON.

        Args:
            record: Python logging record.

        Returns:
            JSON-formatted log line.
        """
        payload = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "module": record.name,
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key.startswith("_") or key in payload or key in {"msg", "args", "levelname", "levelno", "name"}:
                continue
            if key not in {"pathname", "filename", "module", "exc_info", "exc_text", "stack_info", "lineno", "funcName", "created", "msecs", "relativeCreated", "thread", "threadName", "processName", "process", "taskName"}:
                payload[key] = value
        return json.dumps(payload, default=str)


def _configure_root() -> None:
    """Configure root logger with console and rotating daily file handlers."""
    logs_dir = Path("data/logs")
    logs_dir.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    if root.handlers:
        return
    root.setLevel(getattr(logging, config.LOG_LEVEL, logging.INFO))

    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))

    file_path = logs_dir / f"radio_monitor_{datetime.utcnow().date().isoformat()}.log"
    file_handler = logging.FileHandler(file_path)
    file_handler.setFormatter(JsonFormatter())

    root.addHandler(console)
    root.addHandler(file_handler)


def get_logger(name: str) -> logging.Logger:
    """Return a named logger configured for this app.

    Args:
        name: Logger name.

    Returns:
        Configured logger instance.
    """
    _configure_root()
    return logging.getLogger(name)
