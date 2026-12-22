"""Structured (JSON) logs: one line per event, easy to search and chart."""
import json
import logging
import re
import sys
import time
import uuid

logger = logging.getLogger("product")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)
logger.propagate = False

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}")
_TOKEN_RE = re.compile(r"(?:sk-|bearer\s+)[A-Za-z0-9._-]{8,}", re.IGNORECASE)


def scrub_pii(value):
    if isinstance(value, str):
        value = _EMAIL_RE.sub("[REDACTED_EMAIL]", value)
        value = _TOKEN_RE.sub("[REDACTED_TOKEN]", value)
        value = _PHONE_RE.sub("[REDACTED_PHONE]", value)
        return value
    if isinstance(value, dict):
        return {k: scrub_pii(v) for k, v in value.items()}
    if isinstance(value, list):
        return [scrub_pii(v) for v in value]
    return value


def log_event(event, **fields):
    clean_fields = scrub_pii(fields)
    record = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "event": event,
        "request_id": clean_fields.pop("request_id", uuid.uuid4().hex[:8]),
        **clean_fields,
    }
    logger.info(json.dumps(record, ensure_ascii=False))
    return record