import json
import logging
import re
from contextvars import ContextVar
from datetime import datetime, timezone

request_id = ContextVar("request_id", default="")


class RequestContextFilter(logging.Filter):
    def filter(self, record):
        record.request_id = request_id.get()
        return True


class SafeJsonFormatter(logging.Formatter):
    def format(self, record):
        error_code = getattr(record, "error_code", "")
        if not isinstance(error_code, str) or not re.fullmatch(r"[A-Z0-9_-]{1,40}", error_code):
            error_code = ""
        return json.dumps(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "level": record.levelname,
                "operation": record.name,
                "status": record.levelname.lower(),
                "error_code": error_code,
                "request_id": getattr(record, "request_id", ""),
            },
            separators=(",", ":"),
        )
