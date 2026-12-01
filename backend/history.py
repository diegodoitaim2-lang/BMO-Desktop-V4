"""Memorias, historico de conversas e anexos do chat."""
from __future__ import annotations

import base64
import json
import mimetypes
import re
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import nanobot_integration
from backend.common import SAO_PAULO_TZ, load_json, log_event, safe_read_text, write_json
from backend.paths import (
    HISTORY_FILE,
    MEMORY_FILE,
    MEMORY_MD,
    UPLOADS_DIR,
    WORKSPACE_MEMORY_MD,
    WORKSPACE_SOUL_MD,
    WORKSPACE_USER_MD,
)


def nanobot_original_memory() -> dict[str, Any]:
    return nanobot_integration.memory_payload()


def nanobot_original_append_history(text: str, session_key: str | None = None) -> dict[str, Any]:
    return nanobot_integration.append_history(text, session_key=session_key)


memory_lock = threading.RLock()


history_lock = threading.RLock()


def read_items(path: Path) -> list[dict[str, Any]]:
    data = load_json(path, {"items": []})
    items = data.get("items", []) if isinstance(data, dict) else []
    return [item for item in items if isinstance(item, dict)]


def write_items(path: Path, items: list[dict[str, Any]]) -> None:
    write_json(path, {"items": items})


def parse_memory_md_sections(text: str) -> dict[str, Any]:
    """Parse MEMORY.md into structured sections: facts, preferences, projects."""
    result: dict[str, Any] = {
        "facts": [],
        "preferences": [],
        "projects": [],
        "other": [],
    }
    current_section = "other"
    for line in text.splitlines():
        line_stripped = line.strip()
        lower = line_stripped.lower()
        if lower.startswith("# "):
            continue
        if lower.startswith("## fato") or lower.startswith("## conhecimento"):
            current_section = "facts"
            continue
        if lower.startswith("## preferencia") or lower.startswith("## gosto") or lower.startswith("## prefer"):
            current_section = "preferences"
            continue
        if lower.startswith("## projet") or lower.startswith("## trabalho"):
            current_section = "projects"
            continue
        if lower.startswith("## "):
            current_section = "other"
            continue
        if line_stripped and not line_stripped.startswith("#"):
            result[current_section].append(line_stripped)
    return result


def read_memories() -> list[dict[str, Any]]:
    with memory_lock:
        items = read_items(MEMORY_FILE)

        # Dados do MEMORY.md real do Nanobot (workspace/memory/MEMORY.md)
        nanobot_memory_text = ""
        nanobot_sections: dict[str, Any] = {}
        if WORKSPACE_MEMORY_MD.exists():
            nanobot_memory_text = safe_read_text(WORKSPACE_MEMORY_MD)
            nanobot_sections = parse_memory_md_sections(nanobot_memory_text)
            items.append({
                "id": "nanobot-memory-md",
                "text": nanobot_memory_text[-3000:],
                "source": "Nanobot MEMORY.md",
                "sections": nanobot_sections,
            })

        # SOUL.md e USER.md do workspace do Nanobot
        for key, path, label in [
            ("nanobot-soul", WORKSPACE_SOUL_MD, "SOUL.md"),
            ("nanobot-user", WORKSPACE_USER_MD, "USER.md"),
        ]:
            if path and path.exists():
                content = safe_read_text(path)[-2000:]
                items.append({"id": key, "text": content, "source": label})

        # MEMORY.md do BMO (backup local)
        if MEMORY_MD.exists():
            bmo_md_text = safe_read_text(MEMORY_MD)[-2000:]
            items.append({"id": "bmo-memory-md", "text": bmo_md_text, "source": "BMO MEMORY.md"})

        return items


def append_memory_note(user_text: str) -> None:
    clean = " ".join(user_text.strip().split())
    if not clean:
        return
    lower = clean.lower()
    if not any(marker in lower for marker in ("meu ", "minha ", "lembre", "prefiro", "eu gosto", "objetivo", "projeto")) and len(clean) < 80:
        return
    with memory_lock:
        MEMORY_MD.parent.mkdir(parents=True, exist_ok=True)
        if not MEMORY_MD.exists():
            MEMORY_MD.write_text("# Memoria do BMO\n\n", encoding="utf-8")
        WORKSPACE_MEMORY_MD.parent.mkdir(parents=True, exist_ok=True)
        if not WORKSPACE_MEMORY_MD.exists():
            WORKSPACE_MEMORY_MD.write_text("# Memoria do BMO\n\n", encoding="utf-8")
        note = f"- {time.strftime('%Y-%m-%d %H:%M')}: Usuario disse: {clean[:500]}\n"
        with MEMORY_MD.open("a", encoding="utf-8") as file:
            file.write(note)
        with WORKSPACE_MEMORY_MD.open("a", encoding="utf-8") as file:
            file.write(note)


def read_history() -> list[dict[str, Any]]:
    with history_lock:
        data = load_json(HISTORY_FILE, {"sessions": []})
        sessions = data.get("sessions", []) if isinstance(data, dict) else []
        return sessions if isinstance(sessions, list) else []


def write_history(sessions: list[dict[str, Any]]) -> None:
    with history_lock:
        write_json(HISTORY_FILE, {"sessions": sessions})


def history_export_payload(payload: dict[str, Any]) -> dict[str, Any]:
    requested_format = str(payload.get("format") or "txt").lower()
    export_format = requested_format if requested_format in {"txt", "json", "md"} else "txt"
    session_id = str(payload.get("sessionId") or "").strip()
    sessions = read_history()
    selected = [session for session in sessions if session.get("id") == session_id] if session_id else sessions
    date_label = datetime.now(SAO_PAULO_TZ).strftime("%Y-%m-%d")
    filename = f"BMO_conversa_{date_label}.{export_format}"
    if export_format == "json":
        content = json.dumps({"sessions": selected}, ensure_ascii=False, indent=2, default=str)
        mime = "application/json"
    else:
        parts: list[str] = []
        for session in selected:
            title = str(session.get("title") or "Conversa BMO")
            created = session.get("createdAt") or session.get("updatedAt") or 0
            when = datetime.fromtimestamp(int(created or time.time()), SAO_PAULO_TZ).strftime("%Y-%m-%d %H:%M")
            if export_format == "md":
                parts.append(f"# {title}\n\nCriada em: {when}\n")
                for message in session.get("messages") or []:
                    role = "Voce" if str(message.get("role")) == "user" else "BMO"
                    parts.append(f"## {role}\n\n{str(message.get('text') or '').strip()}\n")
            else:
                parts.append(f"{title}\nCriada em: {when}\n")
                for message in session.get("messages") or []:
                    role = "Voce" if str(message.get("role")) == "user" else "BMO"
                    parts.append(f"{role}: {str(message.get('text') or '').strip()}\n")
        content = "\n".join(parts).strip() + ("\n" if parts else "")
        mime = "text/markdown" if export_format == "md" else "text/plain"
    return {"ok": True, "filename": filename, "format": export_format, "mime": mime, "content": content, "sessionCount": len(selected)}


def safe_upload_name(name: str, fallback: str) -> str:
    clean = Path(str(name or fallback)).name
    clean = re.sub(r"[^A-Za-z0-9_. -]", "_", clean).strip(" .")
    return clean or fallback


def decode_data_url(value: str) -> tuple[str, bytes]:
    header, encoded = value.split(",", 1)
    media_type = "application/octet-stream"
    if header.startswith("data:"):
        media_type = header[5:].split(";", 1)[0] or media_type
    return media_type, base64.b64decode(encoded)


def process_chat_attachments(raw_attachments: Any) -> list[dict[str, Any]]:
    if not isinstance(raw_attachments, list):
        return []
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    processed: list[dict[str, Any]] = []
    for index, item in enumerate(raw_attachments[:12]):
        if not isinstance(item, dict):
            continue
        name = safe_upload_name(str(item.get("name") or ""), f"anexo_{index + 1}")
        media_type = str(item.get("type") or mimetypes.guess_type(name)[0] or "application/octet-stream")
        text_value = str(item.get("text") or "")
        content = b""
        try:
            url = str(item.get("url") or "")
            if url.startswith("data:") and "," in url:
                detected_type, content = decode_data_url(url)
                if not item.get("type"):
                    media_type = detected_type
            elif text_value:
                content = text_value.encode("utf-8")
                if media_type == "application/octet-stream":
                    media_type = "text/plain"
            else:
                continue
        except Exception as error:
            log_event("attachment_decode_failed", name=name, error=str(error))
            continue
        stamp = time.strftime("%Y%m%d_%H%M%S")
        target = UPLOADS_DIR / f"{stamp}_{uuid.uuid4().hex[:8]}_{name}"
        target.write_bytes(content)
        kind = "image" if media_type.startswith("image/") else "text" if media_type.startswith("text/") or target.suffix.lower() in {".txt", ".md", ".json", ".csv", ".py", ".html", ".css", ".js", ".ts"} else "file"
        entry: dict[str, Any] = {
            "name": name,
            "type": media_type,
            "kind": kind,
            "size": len(content),
            "path": str(target),
        }
        if kind == "text":
            entry["text"] = content.decode("utf-8", errors="replace")[:4000]
        processed.append(entry)
    return processed


def attachment_context(attachments: list[dict[str, Any]]) -> str:
    if not attachments:
        return ""
    lines = ["Anexos recebidos e salvos:"]
    for item in attachments:
        line = f"- {item.get('name')} ({item.get('kind')}, {item.get('type')}, {item.get('size')} bytes) em {item.get('path')}"
        if item.get("text"):
            line += f"\n  Conteudo: {str(item.get('text'))[:1200]}"
        elif item.get("kind") == "image":
            line += "\n  Imagem salva localmente para referencia."
        lines.append(line)
    return "\n".join(lines)


def make_session_title(text: str) -> str:
    clean = " ".join(text.strip().split())
    return "Nova conversa" if not clean else clean[:54] + ("..." if len(clean) > 54 else "")


# ---------------------------------------------------------------------------
# DEPRECATED: Motores de chat manuais antigos.
# Nao sao mais usados pelo fluxo principal de chat.
# O NanobotRuntime (via nanobot_integration.chat) e a unica via.
# Mantidos apenas como referencia — nao chamar.
# ---------------------------------------------------------------------------


def save_chat_turn(session_id: str | None, user_text: str, reply_text: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
    now = int(time.time())
    with history_lock:
        sessions = read_history()
        selected = next((session for session in sessions if session.get("id") == session_id), None) if session_id else None
        if selected is None:
            selected = {"id": session_id or str(int(time.time() * 1000)), "title": make_session_title(user_text), "createdAt": now, "messages": []}
            sessions.insert(0, selected)
        selected["updatedAt"] = now
        selected["preview"] = reply_text[:140]
        if metadata:
            selected.setdefault("metadata", {}).update(metadata)
        selected.setdefault("messages", []).append({"role": "user", "text": user_text, "createdAt": now})
        selected.setdefault("messages", []).append({"role": "bmo", "text": reply_text, "createdAt": now})
        write_history(sessions)
    append_memory_note(user_text)
    try:
        nanobot_original_append_history(f"USER: {user_text}\nBMO: {reply_text}", session_key=f"bmo_desktop:{selected['id']}")
    except Exception as error:
        log_event("nanobot_history_append_failed", error=str(error))
    return selected
