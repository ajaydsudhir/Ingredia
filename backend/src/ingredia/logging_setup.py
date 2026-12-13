import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any


class JsonFormatter(logging.Formatter):
    """Render each log record as one JSON object per line.

    Pass structured fields with extra={"ingredia": {...}}.
    """

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            **getattr(record, "ingredia", {}),
        }
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload)


class _JsonStdoutHandler(logging.StreamHandler[Any]):
    """Marks the handler this app installed, so configure_logging can replace only it."""


def configure_logging(level: str = "INFO") -> None:
    """Install one JSON stdout handler. Other handlers (e.g. test capture) are left alone."""
    root = logging.getLogger()
    root.handlers = [h for h in root.handlers if not isinstance(h, _JsonStdoutHandler)]
    handler = _JsonStdoutHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
    root.setLevel(level.upper())
