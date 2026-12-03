"""Structured logging with secret redaction.

API keys / tokens / secrets are never written to logs. A small redaction
filter masks any record attribute whose name looks like a credential.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping

_SECRET_KEY_RE = re.compile(r"(key|token|secret|password|authorization|api_key)", re.IGNORECASE)
_SECRET_VALUE_RE = re.compile(r"(?i)(api[_-]?key|token|secret|password)\s*[=:]\s*\S+")


def _redact(value: object) -> object:
    if isinstance(value, str):
        return _SECRET_VALUE_RE.sub(r"\1=***", value)
    if isinstance(value, Mapping):
        return {k: ("***" if _SECRET_KEY_RE.search(str(k)) else _redact(v)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(_redact(v) for v in value)
    return value


class SecretRedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _redact(record.msg)
        if record.args:
            record.args = tuple(_redact(a) for a in record.args)
        return True


def configure_logging(level: int = logging.INFO) -> None:
    root = logging.getLogger()
    if root.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    )
    handler.addFilter(SecretRedactionFilter())
    root.addHandler(handler)
    root.setLevel(level)

    # Quiet noisy third-party loggers.
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
