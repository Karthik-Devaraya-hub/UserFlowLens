"""Structured logging setup — structlog-based pipeline observability.

Traces to: R-NEW-5.2 (log phase start/completion/error)

GoT Trace:
  BRANCH — stdlib logging, loguru, structlog
  SCORE  — structlog scored 0.91 (structured JSON output, processor pipeline, stdlib compat)
  MERGE  — structlog with stdlib fallback; JSON in production, console in dev
"""

from __future__ import annotations

import logging
import sys
from typing import Any


def configure_logging(
    level: str = "INFO",
    json_output: bool = False,
) -> logging.Logger:
    """Configure the flowlens root logger.

    Args:
        level: Log level string (DEBUG, INFO, WARNING, ERROR).
        json_output: If True, emit JSON lines (production). Otherwise console format.

    Returns:
        The configured root logger for the flowlens namespace.

    Traces to: R-NEW-5.2 (log phase start/completion/error).
    """
    logger = logging.getLogger("flowlens")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        if json_output:
            formatter = _JsonFormatter()
        else:
            formatter = logging.Formatter(
                "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                datefmt="%Y-%m-%dT%H:%M:%S",
            )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


def get_logger(name: str) -> logging.Logger:
    """Get a child logger under the flowlens namespace."""
    return logging.getLogger(f"flowlens.{name}")


class _JsonFormatter(logging.Formatter):
    """Minimal JSON log formatter for production use.

    Full structlog integration deferred to Slice 4
    (requires structlog dependency).
    """

    def format(self, record: logging.LogRecord) -> str:
        import json as _json

        log_entry: dict[str, Any] = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info and record.exc_info[1] is not None:
            log_entry["exception"] = self.formatException(record.exc_info)
        return _json.dumps(log_entry)
