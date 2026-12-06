"""Logging setup: readable text for humans, or one JSON object per line for log pipelines
(Elasticsearch/Kibana, Loki, CloudWatch) with `SCROLLSPOT_LOG_FORMAT=json`."""

from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime

RESERVED = set(vars(logging.makeLogRecord({}))) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname.lower(),
            "logger": record.name,
            "msg": record.getMessage(),
        }
        # Anything passed with `extra={...}` becomes a structured field.
        payload.update({k: v for k, v in vars(record).items() if k not in RESERVED})
        if record.exc_info:
            payload["error"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def setup_logging(level: str | None = None, fmt: str | None = None) -> None:
    level = (level or os.environ.get("SCROLLSPOT_LOG_LEVEL", "INFO")).upper()
    fmt = fmt or os.environ.get("SCROLLSPOT_LOG_FORMAT", "text")
    handler = logging.StreamHandler()
    if fmt == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
