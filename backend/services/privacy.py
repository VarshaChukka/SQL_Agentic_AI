"""Redact sensitive fields before provider, diagnostic and persistence boundaries."""
import math
import re
from config import get_settings

PRIVATE = re.compile(r"password|passwd|private[_-]?key|connection[_-]?string|database[_-]?url|dsn|authorization|api[_-]?key|secret|credential|session[_-]?token|(?:access|refresh)[_-]?token|cookie|otp", re.I)
SENSITIVE_TEXT = re.compile(r"\b(?:bearer|basic)\s+\S+|(?:password|passwd|api[_-]?key|secret|token|cookie|otp)\s*['\x22]?\s*[:=]\s*\S+|://[^/\s]+:[^/\s]+@|-----BEGIN .*PRIVATE KEY-----|\b(?:gsk_|sk-|AIza)[\w-]+|(?<![\w-])[A-Za-z0-9_-]{40,}(?![\w-])|\beyJ[\w-]+\.[\w-]+\.[\w-]+", re.I)


def safe_text(value, maximum=None):
    value = str(value or "").replace("\0", "")
    if SENSITIVE_TEXT.search(value) or (PRIVATE.search(value) and ("'" in value or '"' in value)):
        # A quoted SQL literal can contain a secret even when it precedes its alias.
        return "[redacted]", True
    raw = value.encode()
    limit = maximum if maximum is not None else getattr(get_settings(), "history_field_bytes", 65536)
    return raw[:limit].decode(errors="ignore"), len(raw) > limit


def clean(value):
    if isinstance(value, dict):
        custom = {key.casefold() for key in getattr(get_settings(),"sensitive_field_names",())}
        return {safe_text(k)[0]: "[redacted]" if PRIVATE.search(str(k)) or str(k).casefold() in custom
                else clean(v) for k,v in value.items()}
    if isinstance(value, (list,tuple)):
        return [clean(v) for v in value]
    if isinstance(value,float) and not math.isfinite(value):
        return str(value)
    if isinstance(value,str):
        return safe_text(value)[0]
    return value
