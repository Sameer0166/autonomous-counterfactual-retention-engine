"""Structured JSON logging. Details stay server-side; users only ever see generic messages."""
import json
import logging
import sys
from collections import deque
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler

from app.config import ROOT, get_setting


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "level": record.levelname,
            "event": record.getMessage(),
            **getattr(record, "fields", {}),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def log_path():
    return get_setting("LOG_PATH") or str(ROOT / "logs" / "app.log")


def get_logger() -> logging.Logger:
    logger = logging.getLogger("retention")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    logger.propagate = False
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    try:
        path = log_path()
        (ROOT / "logs").mkdir(exist_ok=True)
        handlers.append(RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"))
    except OSError:
        pass  # read-only filesystem: stdout is still captured by the host
    for handler in handlers:
        handler.setFormatter(_JsonFormatter())
        logger.addHandler(handler)
    return logger


def log_event(event: str, level: int = logging.INFO, **fields) -> None:
    get_logger().log(level, event, extra={"fields": fields})


def log_exception(event: str, **fields) -> None:
    get_logger().error(event, exc_info=True, extra={"fields": fields})


def tail_log(max_lines: int = 200) -> str:
    try:
        with open(log_path(), encoding="utf-8", errors="replace") as handle:
            return "".join(deque(handle, maxlen=max_lines))
    except OSError:
        return ""
