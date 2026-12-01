"""Prepara a pasta do BMO no computador do usuario (primeira abertura e reparos)."""
from __future__ import annotations

import shutil
from pathlib import Path

from backend.audio import ensure_user_voices_readme
from backend.bmo_texts import BMO_AGENTS_MD, BMO_HEARTBEAT_MD, BMO_IDENTITY_MD, DEFAULT_SOUL_MD
from backend.paths import (
    APP_DATA_DIR,
    CONFIG_DIR,
    HISTORY_DIR,
    HISTORY_FILE,
    LEGACY_APP_DATA_DIR,
    LOG_DIR,
    MEMORY_DIR,
    MEMORY_FILE,
    MEMORY_MD,
    NANOBOT_RUNTIME_CONFIG,
    REMINDERS_FILE,
    REMINDER_DIR,
    ROOT,
    RUNTIME_APP_CONFIG,
    RUNTIME_CONFIG,
    RUNTIME_WORKSPACE,
    SESSION_DIR,
    SOUL_MD,
    SUBAGENTS_FILE,
    TASKS_FILE,
    UPLOADS_DIR,
    USER_MD,
    USER_VOICES_DIR,
    VOICE_DIR,
    WORKSPACE_MEMORY_DIR,
    WORKSPACE_MEMORY_MD,
    WORKSPACE_SOUL_MD,
    WORKSPACE_USER_MD,
)


def copy_if_missing(source: Path, target: Path) -> None:
    if target.exists() or not source.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir():
        shutil.copytree(source, target, dirs_exist_ok=True)
    else:
        shutil.copy2(source, target)


def write_text_if_missing(path: Path, content: str) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def soul_text_needs_default(text: str) -> bool:
    normalized = " ".join(text.strip().lower().split())
    if not normalized:
        return True
    if normalized in {"# alma do bmo", "# alma do bmo #"}:
        return True
    return len(normalized) < 200 or "voce e o bmo" not in normalized


def bundled_soul_text() -> str:
    for source in (ROOT / "SOUL.md", ROOT / "config" / "SOUL.md"):
        try:
            text = source.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            continue
        if text and not soul_text_needs_default(text):
            return text + "\n"
    return DEFAULT_SOUL_MD.strip() + "\n"


def ensure_soul_file(path: Path) -> None:
    text = ""
    if path.exists():
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
    if soul_text_needs_default(text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(bundled_soul_text(), encoding="utf-8")


def merge_markdown_if_needed(source: Path, target: Path) -> None:
    if not source.exists():
        return
    try:
        source_text = source.read_text(encoding="utf-8", errors="replace").strip()
        target_text = target.read_text(encoding="utf-8", errors="replace") if target.exists() else ""
    except OSError:
        return
    if not source_text:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target_text.strip():
        target.write_text(source_text + "\n", encoding="utf-8")
        return
    existing = {line.strip() for line in target_text.splitlines() if line.strip()}
    additions = []
    for line in source_text.splitlines():
        normalized = line.strip()
        if normalized and normalized not in existing:
            additions.append(line.rstrip())
            existing.add(normalized)
    if additions:
        with target.open("a", encoding="utf-8") as file:
            file.write("\n\n" + "\n".join(additions) + "\n")


def dedupe_markdown_file(path: Path) -> None:
    if not path.exists():
        return
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    seen: set[str] = set()
    lines: list[str] = []
    for line in text.splitlines():
        normalized = line.strip()
        if not normalized:
            if lines and lines[-1] != "":
                lines.append("")
            continue
        if normalized in seen:
            continue
        seen.add(normalized)
        lines.append(line.rstrip())
    cleaned = "\n".join(lines).strip() + "\n"
    if cleaned != text:
        path.write_text(cleaned, encoding="utf-8")


def _ensure_nanobot_workspace_files() -> None:
    """Cria os arquivos de contexto que o nanobot espera no workspace."""
    templates_root = ROOT / "nanobot" / "templates"
    workspace = RUNTIME_WORKSPACE
    # AGENTS.md
    agents_source = templates_root / "AGENTS.md"
    agents_target = workspace / "AGENTS.md"
    if not agents_target.exists():
        if agents_source.exists():
            shutil.copy2(agents_source, agents_target)
        else:
            agents_target.write_text(BMO_AGENTS_MD, encoding="utf-8")
    # HEARTBEAT.md
    heartbeat_source = templates_root / "HEARTBEAT.md"
    heartbeat_target = workspace / "HEARTBEAT.md"
    if not heartbeat_target.exists():
        if heartbeat_source.exists():
            shutil.copy2(heartbeat_source, heartbeat_target)
        else:
            heartbeat_target.write_text(BMO_HEARTBEAT_MD, encoding="utf-8")
    # IDENTITY.md
    identity_target = workspace / "IDENTITY.md"
    if not identity_target.exists():
        identity_target.write_text(BMO_IDENTITY_MD, encoding="utf-8")
    # USER.md
    write_text_if_missing(workspace / "USER.md", "# Usuario\n\n_Informacoes do usuario serao atualizadas aqui.\n")
    # memory/MEMORY.md
    (workspace / "memory").mkdir(parents=True, exist_ok=True)
    write_text_if_missing(workspace / "memory" / "MEMORY.md", "# Memoria do BMO\n\n")
    write_text_if_missing(workspace / "memory" / "history.jsonl", "")


def ensure_bmo_home_layout() -> None:
    if not APP_DATA_DIR.exists() and LEGACY_APP_DATA_DIR.exists():
        shutil.copytree(LEGACY_APP_DATA_DIR, APP_DATA_DIR, dirs_exist_ok=True)
    for path in (
        MEMORY_DIR,
        HISTORY_DIR,
        RUNTIME_WORKSPACE,
        WORKSPACE_MEMORY_DIR,
        RUNTIME_WORKSPACE / "sessions",
        RUNTIME_WORKSPACE / "memory",
        SESSION_DIR,
        LOG_DIR,
        CONFIG_DIR,
        VOICE_DIR,
        USER_VOICES_DIR,
        REMINDER_DIR,
        UPLOADS_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)
    copy_if_missing(APP_DATA_DIR / "memory.json", MEMORY_FILE)
    copy_if_missing(APP_DATA_DIR / "MEMORY.md", MEMORY_MD)
    copy_if_missing(APP_DATA_DIR / "history.json", HISTORY_FILE)
    copy_if_missing(APP_DATA_DIR / "reminders.json", REMINDERS_FILE)
    copy_if_missing(APP_DATA_DIR / "subagents.json", SUBAGENTS_FILE)
    copy_if_missing(APP_DATA_DIR / "tasks.json", TASKS_FILE)
    copy_if_missing(LEGACY_APP_DATA_DIR / "config" / "app_config.json", RUNTIME_APP_CONFIG)
    copy_if_missing(LEGACY_APP_DATA_DIR / "config" / "nanobot_config.json", RUNTIME_CONFIG)
    copy_if_missing(LEGACY_APP_DATA_DIR / "config" / "nanobot_runtime_config.json", NANOBOT_RUNTIME_CONFIG)
    if not (CONFIG_DIR / "secrets.dpapi").exists():
        copy_if_missing(LEGACY_APP_DATA_DIR / "config" / "secrets.env", CONFIG_DIR / "secrets.env")
    copy_if_missing(LEGACY_APP_DATA_DIR / "voice", VOICE_DIR)
    ensure_user_voices_readme()
    copy_if_missing(LEGACY_APP_DATA_DIR / "workspace", RUNTIME_WORKSPACE)
    ensure_soul_file(SOUL_MD)
    copy_if_missing(ROOT / "nanobot" / "templates" / "USER.md", USER_MD)
    ensure_soul_file(WORKSPACE_SOUL_MD)
    copy_if_missing(USER_MD, WORKSPACE_USER_MD)
    copy_if_missing(MEMORY_MD, WORKSPACE_MEMORY_MD)
    write_text_if_missing(MEMORY_MD, "# Memoria do BMO\n\n")
    write_text_if_missing(USER_MD, "# Usuario\n\n")
    write_text_if_missing(WORKSPACE_MEMORY_MD, "# Memoria do BMO\n\n")
    write_text_if_missing(WORKSPACE_USER_MD, "# Usuario\n\n")
    write_text_if_missing(WORKSPACE_MEMORY_DIR / "history.jsonl", "")
    # ------------------------------------------------------------------
    # CORRECAO: gerar arquivos de workspace que o nanobot espera encontrar
    # (AGENTS.md, IDENTITY.md, HEARTBEAT.md) para que a IA tenha contexto
    # ------------------------------------------------------------------
    _ensure_nanobot_workspace_files()
    merge_markdown_if_needed(SOUL_MD, WORKSPACE_SOUL_MD)
    merge_markdown_if_needed(WORKSPACE_SOUL_MD, SOUL_MD)
    merge_markdown_if_needed(MEMORY_MD, WORKSPACE_MEMORY_MD)
    merge_markdown_if_needed(WORKSPACE_MEMORY_MD, MEMORY_MD)
    merge_markdown_if_needed(USER_MD, WORKSPACE_USER_MD)
    merge_markdown_if_needed(WORKSPACE_USER_MD, USER_MD)
    for markdown_file in (SOUL_MD, WORKSPACE_SOUL_MD, USER_MD, WORKSPACE_USER_MD, MEMORY_MD, WORKSPACE_MEMORY_MD):
        dedupe_markdown_file(markdown_file)
