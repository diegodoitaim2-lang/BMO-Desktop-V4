"""Desktop boundary validation and last-mile diagnostic redaction."""
import logging
import json
import os
import re
import threading
import sys

_lock = threading.RLock()
_secrets = set()


def register_secrets(values):
    with _lock:
        for value in values:
            if value and len(str(value)) >= 8:
                _secrets.update([str(value), json.dumps(str(value),ensure_ascii=False)[1:-1], json.dumps(str(value),ensure_ascii=True)[1:-1]])


register_secrets(v for k, v in os.environ.items() if any(s in k.upper() for s in ('API_KEY', 'TOKEN', 'PASSWORD', 'SECRET')))


def redact(value):
    text = str(value)
    with _lock:
        for secret in sorted(_secrets, key=len, reverse=True):
            text = text.replace(secret, '[credencial protegida]')
    text = re.sub(r'(?i)(Bearer\s+)[A-Za-z0-9._~+/=-]{8,}', r'\1[credencial protegida]', text)
    text = re.sub(r'(?i)([?&](?:api[_-]?key|token|secret|password|client_secret|code|state)=)[^&\s]+', r'\1[credencial protegida]', text)
    text = re.sub(r'(?i)(https?://)[^/\s@]+@', r'\1[credencial protegida]@', text)
    return text


def register_sensitive_fields(value):
    if isinstance(value, dict):
        for key, item in value.items():
            name = re.sub(r'[^a-z]', '', str(key).lower())
            if name in {'proxy','callbackurl'} or any(word in name for word in ('apikey', 'token', 'password', 'secret', 'authorization')):
                if isinstance(item, str):
                    register_secrets([item, *item.split(',')])
                elif isinstance(item, list):
                    register_secrets(x for x in item if isinstance(x, str))
            register_sensitive_fields(item)
    elif isinstance(value, list):
        for item in value:
            register_sensitive_fields(item)


class RedactingFormatter(logging.Formatter):
    def format(self, record):
        return redact(super().format(record))


_sdk_logging_ready = False


def install_sdk_logging():
    global _sdk_logging_ready
    if _sdk_logging_ready:
        return
    from loguru import logger
    logger.remove()
    logger.add(lambda message: sys.stderr.write(redact(str(message))), level='INFO',
               backtrace=False, diagnose=False, colorize=False)
    _sdk_logging_ready = True

