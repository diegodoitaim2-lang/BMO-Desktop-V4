from __future__ import annotations

import json
import os
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ToolContext:
    workspace: Path
    app_data_dir: Path
    root: Path
    env: dict[str, str]


class ToolError(RuntimeError):
    pass


def _tool_log(event: str, **fields: Any) -> None:
    try:
        payload = {"event": event, **fields}
        sys.stderr.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")
    except Exception as exc:
        os.write(2, f"BMO tool log failed: {exc}\n".encode("utf-8", errors="replace"))


def _json_load(path: Path, fallback: Any) -> Any:
    if not path.exists():
        return fallback
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        _tool_log("json_read_missing", path=str(path), error=str(exc))
        return fallback
    except Exception as exc:
        _tool_log("json_read_failed", path=str(path), error=str(exc))
        return fallback


def _json_write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _now() -> int:
    return int(time.time())


_long_tasks_lock = threading.Lock()
_long_task_threads: dict[str, threading.Thread] = {}


def _longtask_file(ctx: ToolContext) -> Path:
    return ctx.app_data_dir / "longtasks" / "tasks.json"


def _load_longtasks(ctx: ToolContext) -> list[dict[str, Any]]:
    data = _json_load(_longtask_file(ctx), {"items": []})
    return data.get("items", []) if isinstance(data, dict) else []


def _save_longtasks(ctx: ToolContext, items: list[dict[str, Any]]) -> None:
    _json_write(_longtask_file(ctx), {"items": items})


def _update_longtask(ctx: ToolContext, task_id: str, **changes: Any) -> None:
    with _long_tasks_lock:
        items = _load_longtasks(ctx)
        for item in items:
            if str(item.get("id")) == task_id:
                item.update(changes)
                break
        _save_longtasks(ctx, items)


def longtask_status(ctx: ToolContext, task_id: str | None = None) -> dict[str, Any]:
    with _long_tasks_lock:
        items = _load_longtasks(ctx)
    if task_id:
        item = next((item for item in items if str(item.get("id")) == str(task_id)), None)
        if not item:
            raise ToolError("Tarefa longa nao encontrada.")
        return {"ok": True, "task": item}
    return {"ok": True, "items": items}


def longtask_mark_notified(ctx: ToolContext, task_id: str) -> dict[str, Any]:
    if not task_id:
        raise ToolError("ID da tarefa longa ausente.")
    with _long_tasks_lock:
        items = _load_longtasks(ctx)
        for item in items:
            if str(item.get("id")) == str(task_id):
                item["notified"] = True
                item["updatedAt"] = _now()
                break
        _save_longtasks(ctx, items)
    return {"ok": True, "items": items}


def longtask_mark_existing_finished_notified(ctx: ToolContext) -> dict[str, Any]:
    with _long_tasks_lock:
        items = _load_longtasks(ctx)
        marked = 0
        now = _now()
        for item in items:
            if str(item.get("status")) in {"concluido", "erro", "cancelado"} and not item.get("notified"):
                item["notified"] = True
                item["notifiedAt"] = now
                marked += 1
        if marked:
            _save_longtasks(ctx, items)
    return {"ok": True, "marked": marked, "items": items}


def longtask_clear_finished(ctx: ToolContext) -> dict[str, Any]:
    with _long_tasks_lock:
        items = [
            item for item in _load_longtasks(ctx)
            if str(item.get("status")) not in {"concluido", "erro", "cancelado"}
        ]
        _save_longtasks(ctx, items)
    return {"ok": True, "items": items}


def longtask_clear(ctx: ToolContext, task_id: str) -> dict[str, Any]:
    """Remove um unico subagente finished da lista, por ID."""
    with _long_tasks_lock:
        items = _load_longtasks(ctx)
        before = len(items)
        items = [item for item in items if str(item.get("id")) != task_id]
        if len(items) < before:
            _save_longtasks(ctx, items)
    return {"ok": True, "cleared": before - len(items)}


def longtask_cancel(ctx: ToolContext, task_id: str) -> dict[str, Any]:
    _update_longtask(ctx, task_id, status="cancelado", updatedAt=_now())
    return longtask_status(ctx, task_id)


def registry() -> dict[str, Any]:
    tools = [
        {"name": "file.list", "description": "Lista arquivos dentro do workspace.", "scopes": ["core", "filesystem"]},
        {"name": "file.read", "description": "Le arquivo de texto dentro do workspace.", "scopes": ["core", "filesystem"]},
        {"name": "file.write", "description": "Escreve arquivo dentro do workspace.", "scopes": ["core", "filesystem"]},
        {"name": "file.delete", "description": "Remove arquivo ou pasta dentro do workspace.", "scopes": ["filesystem"]},
        {"name": "file.move", "description": "Move arquivo dentro do workspace.", "scopes": ["filesystem"]},
        {"name": "shell.exec", "description": "Executa comando permitido no workspace.", "scopes": ["sandbox"]},
        {"name": "web.search", "description": "Busca web simples.", "scopes": ["web"]},
        {"name": "cron", "description": "Cria, lista, executa e remove jobs.", "scopes": ["scheduler"]},
        {"name": "longtask", "description": "Executa tarefas assincronas monitoraveis.", "scopes": ["async"]},
        {"name": "memory.vector", "description": "Memoria vetorial local baseada em similaridade lexical.", "scopes": ["memory"]},
        {"name": "channel", "description": "Envio por canais configurados.", "scopes": ["channels"]},
    ]
    return {"ok": True, "tools": tools}

