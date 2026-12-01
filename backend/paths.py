"""Caminhos e pastas do BMO (app instalado e dados do usuario)."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path


def app_root() -> Path:
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        resource_dir = exe_dir.parent if exe_dir.name.lower() == "bmo_backend" else exe_dir
        if (resource_dir / "config").exists() or (resource_dir / "piper").exists() or (resource_dir / "wakeword.onnx").exists():
            return resource_dir
        return exe_dir
    return Path(__file__).resolve().parents[1]


ROOT = app_root()
APP_CONFIG = ROOT / "config" / "app_config.json"
NANOBOT_CONFIG = ROOT / "config" / "nanobot_config.json"
LEGACY_APP_DATA_DIR = Path(os.environ.get("LOCALAPPDATA") or (ROOT / "data")) / "BMO"
BMO_HOME = Path(os.environ.get("BMO_HOME") or (Path.home() / ".bmo"))
os.environ.setdefault("BMO_HOME", str(BMO_HOME))
APP_DATA_DIR = BMO_HOME
CONFIG_DIR = APP_DATA_DIR / "config"
MEMORY_DIR = APP_DATA_DIR / "memory"
HISTORY_DIR = APP_DATA_DIR / "history"
SESSION_DIR = APP_DATA_DIR / "sessions"
LOG_DIR = APP_DATA_DIR / "logs"
VOICE_DIR = APP_DATA_DIR / "voice"
# Pasta do usuario para vozes extras do Piper (.onnx + .onnx.json).
USER_VOICES_DIR = APP_DATA_DIR / "vozes"
REMINDER_DIR = APP_DATA_DIR / "reminders"
RUNTIME_APP_CONFIG = CONFIG_DIR / "app_config.json"
RUNTIME_CONFIG = CONFIG_DIR / "nanobot_config.json"
NANOBOT_RUNTIME_CONFIG = CONFIG_DIR / "nanobot_runtime_config.json"
RUNTIME_WORKSPACE = APP_DATA_DIR / "workspace"
DESKTOP_DIR = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
REPORTS_DIR = DESKTOP_DIR if DESKTOP_DIR.exists() else RUNTIME_WORKSPACE

def find_nanobot_source() -> Path:
    candidates = [
        ROOT,
        ROOT / "runtime" / "nanobot",
    ]
    env_source = os.environ.get("BMO_NANOBOT_SOURCE")
    if env_source:
        candidates.append(Path(env_source))
    for path in candidates:
        if (path / "nanobot").exists():
            return path
        if path.name == "nanobot" and (path / "__init__.py").exists():
            return path.parent
    return ROOT


NANOBOT_SOURCE = find_nanobot_source()
BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = int(os.environ.get("BMO_BACKEND_PORT") or "8787")
BACKEND_STARTED_AT = int(time.time())


def first_existing_path(*paths: Path) -> Path:
    for path in paths:
        if path.exists():
            return path
    return paths[0]


PIPER_ROOT = first_existing_path(ROOT / "piper", ROOT / "runtime" / "piper")
PIPER_EXE = first_existing_path(PIPER_ROOT / "piper" / "piper.exe", ROOT / "runtime" / "piper" / "piper" / "piper.exe")
PIPER_MODEL = first_existing_path(PIPER_ROOT / "pt_BR-faber-medium.onnx", ROOT / "runtime" / "piper" / "pt_BR-faber-medium.onnx")
PIPER_ESPEAK = first_existing_path(PIPER_ROOT / "piper" / "espeak-ng-data", ROOT / "runtime" / "piper" / "piper" / "espeak-ng-data")
WHISPER_ROOT = first_existing_path(ROOT / "whisper.cpp", ROOT / "runtime" / "whisper.cpp")
WHISPER_EXE = first_existing_path(WHISPER_ROOT / "Win32" / "Release" / "whisper-cli.exe", ROOT / "runtime" / "whisper.cpp" / "Win32" / "Release" / "whisper-cli.exe")
WHISPER_MODEL_FILES = {"tiny": "ggml-tiny.bin", "base": "ggml-base.bin", "small": "ggml-small.bin"}
SOUNDS_ROOT = first_existing_path(ROOT / "sounds", ROOT / "runtime" / "sounds")
UPLOADS_DIR = APP_DATA_DIR / "uploads"
MEMORY_FILE = MEMORY_DIR / "memory.json"
MEMORY_MD = MEMORY_DIR / "MEMORY.md"
SOUL_MD = MEMORY_DIR / "SOUL.md"
USER_MD = MEMORY_DIR / "USER.md"
WORKSPACE_MEMORY_DIR = RUNTIME_WORKSPACE / "memory"
WORKSPACE_MEMORY_MD = WORKSPACE_MEMORY_DIR / "MEMORY.md"
WORKSPACE_SOUL_MD = RUNTIME_WORKSPACE / "SOUL.md"
WORKSPACE_USER_MD = RUNTIME_WORKSPACE / "USER.md"
HISTORY_FILE = HISTORY_DIR / "history.json"
REMINDERS_FILE = REMINDER_DIR / "reminders.json"
SUBAGENTS_FILE = SESSION_DIR / "subagents.json"
TASKS_FILE = SESSION_DIR / "tasks.json"
WAKEWORD_MODEL = first_existing_path(ROOT / "wakeword.onnx", ROOT / "runtime" / "wakeword.onnx")
