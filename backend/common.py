"""Base compartilhada do servidor do BMO: log, leitura/gravacao de JSON e configuracao."""
from __future__ import annotations

import json
import logging
import logging.handlers
import os
import subprocess
import sys
import threading
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from backend.paths import APP_CONFIG, LOG_DIR, NANOBOT_CONFIG, RUNTIME_APP_CONFIG, RUNTIME_CONFIG
from backend.security import RedactingFormatter
from backend.storage import atomic_json

# Sinais compartilhados entre o chat e a voz.
_chat_busy = threading.Event()
_listen_cancel = threading.Event()


def configure_logging() -> logging.Logger:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("bmo")
    if logger.handlers:
        return logger
    handler = logging.handlers.RotatingFileHandler(LOG_DIR / "bmo.log", maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8")
    # Esconde chaves e tokens antes de gravar no arquivo de log.
    handler.setFormatter(RedactingFormatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


logger = configure_logging()


def log_event(event: str, **fields: Any) -> None:
    payload = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event, **fields}
    try:
        logger.info(json.dumps(payload, ensure_ascii=False, default=str))
    except Exception as error:
        try:
            sys.stderr.write(f"BMO log failed: {error}\n")
        except Exception as secondary_error:
            os.write(2, f"BMO stderr log failed: {secondary_error}\n".encode("utf-8", errors="replace"))


def load_json(path: Path, fallback: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return fallback
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as error:
        log_event("json_read_missing", path=str(path), error=str(error))
        return fallback
    except Exception as error:
        log_event("json_read_failed", path=str(path), error=str(error))
        return fallback


def write_json(path: Path, payload: dict[str, Any] | list[Any]) -> None:
    atomic_json(path, payload)


def safe_read_text(path: Path, default: str = "", *, encoding: str = "utf-8", errors: str = "replace") -> str:
    try:
        raw = path.read_bytes()
        # Detecta e remove BOM automaticamente
        if raw[:3] == b"\xef\xbb\xbf":
            raw = raw[3:]
        return raw.decode(encoding, errors=errors)
    except FileNotFoundError as error:
        log_event("text_read_missing", path=str(path), error=str(error))
        return default
    except Exception as error:
        log_event("text_read_failed", path=str(path), error=str(error))
        return default


def merged_dict(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merged_dict(result[key], value)
        else:
            result[key] = value
    return result


def load_app_config() -> dict[str, Any]:
    return merged_dict(load_json(APP_CONFIG, {}), load_json(RUNTIME_APP_CONFIG, {}))


def write_app_config(config: dict[str, Any]) -> None:
    # So grava nos dados do usuario; o config do app e o padrao que vai no instalador.
    write_json(RUNTIME_APP_CONFIG, config)


def load_nanobot_config() -> dict[str, Any]:
    return merged_dict(load_json(NANOBOT_CONFIG, {}), load_json(RUNTIME_CONFIG, {}))


def write_nanobot_configs(root_config: dict[str, Any], runtime_config: dict[str, Any]) -> None:
    # So grava nos dados do usuario; o config do app e o padrao que vai no instalador.
    write_json(RUNTIME_CONFIG, runtime_config)


def folded(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(text or "").lower())
    return "".join(char for char in normalized if not unicodedata.combining(char))


def windows_process_options() -> tuple[Any, int]:
    startupinfo = None
    creationflags = 0
    if os.name == "nt":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = subprocess.SW_HIDE
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return startupinfo, creationflags


try:
    SAO_PAULO_TZ = ZoneInfo("America/Sao_Paulo")
except Exception as error:
    sys.stderr.write(f"BMO timezone fallback: {error}\n")
    SAO_PAULO_TZ = datetime.now().astimezone().tzinfo
