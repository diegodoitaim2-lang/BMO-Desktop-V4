"""Crash-safe local persistence shared by desktop adapters (not a second SDK store)."""
import json
import os
from pathlib import Path
import tempfile


def atomic_write(path: Path, data: bytes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.' + path.name + '-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def atomic_json(path: Path, value) -> None:
    path=Path(path)
    if path.name in {'nanobot_config.json','nanobot_runtime_config.json'} and path.parent.name=='config':
        from backend.config_secrets import protect_config
        value=protect_config(value,path)
    atomic_write(path, json.dumps(value, ensure_ascii=False, indent=2).encode('utf-8'))
