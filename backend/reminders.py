"""Lembretes (o BMO fala na hora marcada) e lista de tarefas."""
from __future__ import annotations

import threading
import time
import uuid
from datetime import datetime
from typing import Any

from backend.audio import speak_text
from backend.common import SAO_PAULO_TZ, log_event
from backend.history import read_items, write_items
from backend.paths import REMINDERS_FILE, TASKS_FILE


reminders_lock = threading.Lock()


tasks_lock = threading.RLock()


def reminders_status(due_only: bool = False) -> dict[str, Any]:
    with reminders_lock:
        items = read_items(REMINDERS_FILE)
    now = int(time.time())
    if due_only:
        items = [item for item in items if not item.get("completed") and not item.get("notified") and int(item.get("dueAt") or 0) <= now]
    return {"items": items}


def update_reminder(payload: dict[str, Any]) -> dict[str, Any]:
    action = str(payload.get("action") or "create")
    with reminders_lock:
        items = read_items(REMINDERS_FILE)
        if action == "create":
            items.append({"id": uuid.uuid4().hex[:12], "text": str(payload.get("text") or "Lembrete"), "dueAt": int(payload.get("dueAt") or time.time() + 60), "createdAt": int(time.time()), "completed": False, "notified": False})
        elif action == "notify":
            for item in items:
                if item.get("id") == payload.get("id"):
                    item["notified"] = True
        elif action == "complete":
            for item in items:
                if item.get("id") == payload.get("id"):
                    item["completed"] = True
        elif action == "snooze":
            for item in items:
                if item.get("id") == payload.get("id"):
                    item["dueAt"] = int(time.time()) + int(payload.get("minutes") or 5) * 60
                    item["notified"] = False
                    item["backendFired"] = False
                    item.pop("firedAt", None)
        elif action == "delete":
            items = [item for item in items if item.get("id") != payload.get("id")]
        write_items(REMINDERS_FILE, items)
        return {"items": items}


def reminder_due_label(due_at: int) -> str:
    return datetime.fromtimestamp(due_at, SAO_PAULO_TZ).isoformat()


def fire_due_reminders_once() -> None:
    fired: list[tuple[str, int]] = []
    with reminders_lock:
        items = read_items(REMINDERS_FILE)
        now = int(time.time())
        changed = False
        for item in items:
            due_at = int(item.get("dueAt") or 0)
            if item.get("completed") or item.get("backendFired") or due_at > now:
                continue
            text = str(item.get("text") or "Lembrete")
            item["backendFired"] = True
            item["firedAt"] = now
            changed = True
            log_event("reminder_fired", text=text, scheduled_for=reminder_due_label(due_at))
            fired.append((text, due_at))
        if changed:
            write_items(REMINDERS_FILE, items)
    for text, _due_at in fired:
        try:
            speak_text(f"Ei. Lembrete: {text}")
        except Exception as error:
            log_event("reminder_voice_failed", text=text, error=str(error))


def reminder_loop() -> None:
    while True:
        try:
            fire_due_reminders_once()
        except Exception as error:
            log_event("reminder_loop_error", error=str(error))
        time.sleep(1)


def tasks_status() -> dict[str, Any]:
    with tasks_lock:
        return {"items": read_items(TASKS_FILE)}


def update_tasks(payload: dict[str, Any]) -> dict[str, Any]:
    with tasks_lock:
        items = read_items(TASKS_FILE)
        action = str(payload.get("action") or "create")
        if action == "create":
            items.append({"id": uuid.uuid4().hex[:10], "title": str(payload.get("text") or payload.get("title") or "Tarefa"), "status": "pendente", "createdAt": int(time.time())})
        elif action == "delete":
            items = [item for item in items if item.get("id") != payload.get("id")]
        elif action == "complete":
            for item in items:
                if item.get("id") == payload.get("id"):
                    item["status"] = "concluida"
        write_items(TASKS_FILE, items)
        return {"items": items}
