"""
nanobot_runtime.py — Gerencia o AgentLoop real do Nanobot para o BMO.

Substitui o motor de chat manual do BMO pelo AgentLoop completo do Nanobot,
permitindo que TODAS as ferramentas nativas do Nanobot (filesystem, shell,
web search, spawn, cron, memory, MCP, skills, etc.) estejam disponíveis.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

# ============================================================
# Logging
# ============================================================

def _log(event: str, **fields: Any) -> None:
    try:
        sys.stderr.write(
            json.dumps({"event": event, **fields}, ensure_ascii=False, default=str) + "\n"
        )
    except Exception:
        pass


# ============================================================
# Async runner — roda um async callable num thread com event loop
# ============================================================

_ASYNC_LOOP: asyncio.AbstractEventLoop | None = None
_ASYNC_THREAD: threading.Thread | None = None
_ASYNC_LOCK = threading.Lock()


def _ensure_loop() -> asyncio.AbstractEventLoop:
    global _ASYNC_LOOP, _ASYNC_THREAD
    if _ASYNC_LOOP is not None and not _ASYNC_LOOP.is_closed():
        return _ASYNC_LOOP
    with _ASYNC_LOCK:
        if _ASYNC_LOOP is not None and not _ASYNC_LOOP.is_closed():
            return _ASYNC_LOOP
        loop = asyncio.new_event_loop()
        t = threading.Thread(target=loop.run_forever, name="NanobotAsyncLoop", daemon=True)
        t.start()
        _ASYNC_LOOP = loop
        _ASYNC_THREAD = t
        return loop


def _run_async(coro, timeout: float = 300, cancel_event=None) -> Any:
    """Roda uma coroutine e retorna o resultado, seguro para chamar de qualquer thread."""
    loop = _ensure_loop()
    future = asyncio.run_coroutine_threadsafe(coro, loop)
    if cancel_event is not None:
        deadline = time.monotonic() + timeout
        while not future.done():
            if cancel_event.is_set() or time.monotonic() >= deadline:
                future.cancel()
                raise TimeoutError('Conversa cancelada ou tempo esgotado.')
            try:
                return future.result(timeout=.1)
            except TimeoutError:
                if future.done():
                    raise
    try:
        return future.result(timeout=timeout)
    except TimeoutError:
        future.cancel()
        raise


# ============================================================
# Adapter para o SubagentManager do Nanobot
# ============================================================

@dataclass
class _Paths:
    root: Path
    config: Path
    workspace: Path
    app_data: Path
    env: dict[str, str]


# ============================================================
# NanobotRuntime — Singleton que gerencia o AgentLoop
# ============================================================

class NanobotRuntime:
    _instance: "NanobotRuntime | None" = None
    _lock = threading.Lock()

    def __init__(self, paths: _Paths):
        self.paths = paths
        self._agent_loop: Any = None
        self._initialized = False
        self._error = ""
        self._cron_service: Any = None
        self._chat_events = {}
        self._chat_event_lock = threading.Lock()
        self._init()

    @classmethod
    def get_instance(cls) -> "NanobotRuntime":
        if cls._instance is None:
            raise RuntimeError("NanobotRuntime nao foi inicializado. Chame NanobotRuntime.initialize() primeiro.")
        return cls._instance

    @classmethod
    def initialize(cls, root: Path, config_path: Path, workspace: Path, app_data: Path, env: dict[str, str]) -> "NanobotRuntime":
        with cls._lock:
            if cls._instance is not None:
                # Se mudou a config, recria
                return cls._instance
            paths = _Paths(root, config_path, workspace, app_data, env)
            rt = cls(paths)
            cls._instance = rt
            return rt

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            if cls._instance is not None:
                try:
                    cls._instance.close()
                except Exception:
                    pass
                cls._instance = None

    def _init(self) -> None:
        try:
            from backend.migration_backup import prepare_upgrade_backup
            prepare_upgrade_backup(self.paths.app_data)
            self.paths.root.mkdir(parents=True, exist_ok=True)
            self.paths.workspace.mkdir(parents=True, exist_ok=True)

            # Garantir que o nanobot source está no path
            source = str(self.paths.root)
            if source not in sys.path:
                sys.path.insert(0, source)

            # Carregar env vars
            for key, value in self.paths.env.items():
                if value and key not in os.environ:
                    os.environ[key] = value

            # Importar nanobot (deve estar no PYTHONPATH ou sys.path)
            from nanobot.agent.loop import AgentLoop
            from nanobot.agent.memory import MemoryStore
            from nanobot.agent.tools.context import ToolContext
            from nanobot.agent.tools.file_state import FileStates
            from nanobot.agent.tools.loader import ToolLoader
            from nanobot.agent.tools.registry import ToolRegistry
            from nanobot.bus.queue import MessageBus
            from nanobot.config.loader import load_config, resolve_config_env_vars, set_config_path
            from nanobot.config.schema import AgentDefaults, Config
            from nanobot.cron.service import CronService
            from nanobot.providers.factory import make_provider
            from nanobot.security.workspace_access import default_workspace_scope
            from nanobot.session.manager import SessionManager

            # Marcar path do config
            set_config_path(self.paths.config)

            # Carregar config
            config = resolve_config_env_vars(load_config(self.paths.config))
            config.agents.defaults.workspace = str(self.paths.workspace)
            # Legacy BMO configs omitted these flags; omission is not consent.
            raw_config = json.loads(self.paths.config.read_text(encoding="utf-8-sig"))
            raw_tools = raw_config.get("tools", {})
            if "restrictToWorkspace" not in raw_tools and "restrict_to_workspace" not in raw_tools:
                config.tools.restrict_to_workspace = True
            for key, attr in (("exec", "exec"), ("cliApps", "cli_apps")):
                if not raw_tools.get(key, raw_tools.get(attr, {})).get("enable", False):
                    getattr(config.tools, attr).enable = False
            restrict = config.tools.restrict_to_workspace

            # One registry and one session owner for chat and HTTP tools.
            # The official loop supplies runtime, subagent and permission context.
            sessions = SessionManager(self.paths.workspace)
            memory_store = MemoryStore(self.paths.workspace)
            cron_dir = self.paths.config.parent / "cron"
            cron_dir.mkdir(parents=True, exist_ok=True)
            cron_service = CronService(cron_dir / "jobs.json")

            # Bus
            bus = MessageBus()

            # Provider
            provider = make_provider(config)

            # Pegar model presets
            model_presets = {}
            if hasattr(config.agents, 'defaults') and hasattr(config.agents.defaults, 'model_preset'):
                mp = config.agents.defaults.model_preset
                if mp and hasattr(config.agents, 'model_presets'):
                    model_presets = dict(config.agents.model_presets) if config.agents.model_presets else {}

            # Criar AgentLoop
            image_cfgs = (
                config.providers.model_dump()
                if hasattr(config.providers, "model_dump")
                else None
            )

            from nanobot.goal.assembly import install_goal

            context_limit = config.agents.defaults.context_window_tokens
            # Migrate the bundled 32k preset for this 1M-context model.
            if config.agents.defaults.model == "nvidia/nemotron-3-ultra-550b-a55b:free" and context_limit == 32768:
                context_limit = 65536
            loop = AgentLoop(
                builtin_assembly=install_goal,
                bus=bus,
                provider=provider,
                workspace=self.paths.workspace,
                model=config.agents.defaults.model,
                max_iterations=getattr(config.agents.defaults, 'max_tool_iterations', 25),
                context_window_tokens=context_limit,
                max_concurrent_subagents=getattr(config.agents.defaults, 'max_concurrent_subagents', 3),
                restrict_to_workspace=restrict,
                session_manager=sessions,
                cron_service=cron_service,
                tools_config=config.tools,
                provider_snapshot_loader=None,
                timezone="America/Sao_Paulo",
                disabled_skills=list(getattr(config.agents.defaults, 'disabled_skills', [])),
                model_presets=model_presets,
            )

            self._agent_loop = loop
            self._cron_service = cron_service
            self._registry = loop.tools
            self._sessions = sessions
            self._memory_store = loop.context.memory
            self._config = config
            async def run_cron(job):
                if job.id in {'dream', 'heartbeat'} and job.payload.kind == 'system_event':
                    result = await self.features.background(job.id)
                    return result.get('result', '')
                from nanobot.cron.bound_runner import run_bound_cron_job
                from nanobot.cron.session_turns import is_bound_cron_job
                if is_bound_cron_job(job):
                    return await run_bound_cron_job(job, agent=loop, cron=cron_service)
                result = await loop.process_direct(
                    content=job.payload.message,
                    session_key=f"bmo_cron:{job.id}",
                    channel="bmo_desktop", chat_id="local")
                return result.content if result else ""
            cron_service.on_job = run_cron
            _run_async(cron_service.start())
            self._initialized = True
            self._error = ""
            from backend.bmo_features import Features
            self.features = Features(self)
            self.features.apply()
            async def start_bus():
                self._bus_task = asyncio.create_task(loop.run(), name='BMO-session-dispatch')
                from backend.desktop_channels import DesktopChannels
                self.desktop_channels = DesktopChannels(self)
                await self.desktop_channels.start()
            _run_async(start_bus())

            _log("nanobot_runtime_initialized", workspace=str(self.paths.workspace), tools=loop.tool_names)

        except Exception as exc:
            self._error = str(exc)
            self._initialized = False
            _log("nanobot_runtime_init_failed", error=str(exc))
            raise

    @property
    def agent_loop(self) -> Any:
        if not self._initialized or self._agent_loop is None:
            raise RuntimeError(f"NanobotRuntime nao inicializado: {self._error}")
        return self._agent_loop

    @property
    def registry(self) -> Any:
        return self._registry

    @property
    def sessions(self) -> Any:
        return self._sessions

    @property
    def memory_store(self) -> Any | None:
        return self._memory_store

    @property
    def is_ready(self) -> bool:
        return self._initialized and self._agent_loop is not None

    @property
    def error(self) -> str:
        return self._error

    @property
    def tool_names(self) -> list[str]:
        names = set()
        if self._registry:
            names.update(self._registry.tool_names)
        if self._agent_loop is not None:
            names.update(self._agent_loop.tool_names)
        return sorted(names)

    def chat(self, message: str, session_key: str | None = None, *, on_delta=None, cancel_event=None) -> str:
        """Envia mensagem para o AgentLoop real do Nanobot e retorna a resposta."""
        if not self.is_ready:
            raise RuntimeError(f"NanobotRuntime nao esta pronto: {self._error}")

        sk = session_key or "bmo_desktop:local"

        async def stream(text):
            if on_delta is not None:
                on_delta(text)
        event = cancel_event or threading.Event()
        with self._chat_event_lock:
            self._chat_events.setdefault(sk, set()).add(event)
        try:
            result = _run_async(
                self._agent_loop.process_direct(
                    content=message, session_key=sk, channel="bmo_desktop",
                    chat_id=sk.split(':', 1)[-1], on_stream=stream if on_delta is not None else None,
                ), cancel_event=event,
            )
            return (result.content if result else "") or ""
        finally:
            with self._chat_event_lock:
                self._chat_events.get(sk, set()).discard(event)
                if not self._chat_events.get(sk):
                    self._chat_events.pop(sk, None)

    def stop_session(self, session_id):
        with self._chat_event_lock:
            events = list(self._chat_events.get('bmo_desktop:' + session_id, set()))
            for event in events:
                event.set()
        return len(events)

    def execute_tool(self, name: str, params: dict[str, Any] | None = None, session_key: str = "bmo_desktop:local", *, allow_goal: bool = False) -> dict[str, Any]:
        """Executa uma ferramenta via Nanobot ToolRegistry diretamente."""
        if not self.is_ready or not self._registry:
            raise RuntimeError("NanobotRuntime nao esta pronto")

        from nanobot.agent.tools.context import (
            RequestContext,
            bind_request_context,
            reset_request_context,
        )
        from nanobot.security.workspace_access import (
            bind_workspace_scope,
            reset_workspace_scope,
        )
        from nanobot.agent.tools.file_state import bind_file_states, reset_file_states

        generation = None
        if name in {"create_goal", "update_goal"}:
            generation = _run_async(self.sessions.state.get_header(session_key)).generation
        req = RequestContext(
            session_generation=generation,
            channel="bmo_desktop",
            chat_id=session_key.split(':', 1)[-1],
            session_key=session_key,
            metadata={"source": "bmo_desktop"},
            runtime=self._agent_loop.llm_runtime(),
            workspace=self.paths.workspace,
        )
        request_token = bind_request_context(req)
        scope_token = bind_workspace_scope(self._agent_loop.workspace_scopes.default())
        fs_token = bind_file_states(self._agent_loop._file_state_store.for_session(session_key))

        try:
            async def execute():
                from nanobot.agent.goal_permission import goal_mutation_permission
                with goal_mutation_permission(allow_goal):
                    return await self._registry.execute(name, params or {})
            result = _run_async(execute())
            if isinstance(result, dict):
                return result
            failed = bool(getattr(result, "is_error", False))
            return {"ok": not failed, "result": str(result), **({"error": str(result)} if failed else {})}
        finally:
            reset_workspace_scope(scope_token)
            reset_request_context(request_token)
            reset_file_states(fs_token)

    def delete_session(self, session_id: str) -> bool:
        key = f"bmo_desktop:{session_id}"
        return _run_async(self._delete_key(key))

    async def _delete_key(self, key):
        await self.agent_loop.subagents.cancel_by_session(key)
        await self.agent_loop.discard_session(key)
        for job in self._cron_service.list_bound_cron_jobs_for_session(key):
            self._cron_service.remove_job(job.id)
        removed = await self.sessions.state.delete(key)
        memory = self.memory_store
        with memory._append_lock:
            records = memory._read_entries()
            memory._write_entries([row for row in records if row.get('session_key') != key])
        return removed

    def clear_conversations(self):
        async def clear():
            background = getattr(self.features, 'background_task', None)
            if background is not None and background is not asyncio.current_task():
                background.cancel()
                await asyncio.gather(background, return_exceptions=True)
            for row in await self.sessions.state.list_sessions():
                if not row['key'].startswith('dream:'):
                    await self._delete_key(row['key'])
            memory = self.memory_store
            with memory._append_lock:
                # Includes pre-migration records that did not carry a session key.
                memory._write_entries([])
            return True
        return _run_async(clear())

    def definitions(self) -> list[dict[str, Any]]:
        """Retorna definições de tools para expor ao LLM."""
        if not self._registry:
            return []
        return self._registry.get_definitions()

    def tool_info(self, name: str) -> dict[str, Any]:
        """Retorna definição detalhada de uma tool específica."""
        definitions = self.definitions()
        for definition in definitions:
            fn = definition.get("function", {}) if isinstance(definition, dict) else {}
            if fn.get("name") == name:
                return {"ok": True, "tool": definition, "source": "nanobot-original"}
        return {"ok": False, "error": f"Tool not found: {name}"}

    def append_history(self, text: str, session_key: str | None = None) -> dict[str, Any]:
        """Adiciona entrada ao histórico via MemoryStore."""
        if not self._memory_store:
            return {"ok": False, "error": "MemoryStore is not loaded"}
        try:
            cursor = self._memory_store.append_history(text, session_key=session_key)
            return {"ok": True, "cursor": cursor, "historyPath": str(self._memory_store.history_file)}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def memory_payload(self) -> dict[str, Any]:
        """Retorna memória, alma e usuário salvos."""
        if not self._memory_store:
            return {"ok": False, "error": "MemoryStore is not loaded"}
        try:
            return {
                "ok": True,
                "memory": self._memory_store.read_memory(),
                "soul": self._memory_store.read_soul(),
                "user": self._memory_store.read_user(),
                "historyPath": str(self._memory_store.history_file),
                "memoryPath": str(self._memory_store.memory_file),
            }
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def spawn_subagent(self, task: str, label: str | None = None) -> dict[str, Any]:
        """Cria e executa um subagente via AgentLoop em thread separada.

        Retorna dict com ok=True/False, id, title, status.
        """
        try:
            before = {item['id'] for item in self.subagent_items()}
            result = self.execute_tool("subagent", {"action": "create", "task": task, "label": label or task[:80]})
            if not result.get("ok"):
                return result
            created = next((item for item in self.subagent_items() if item['id'] not in before), None)
            return {"ok": True, **(created or {}), "result": result.get("result")}
        except Exception as e:
            _log("spawn_subagent_failed", task=task, error=str(e))
            return {"ok": False, "error": str(e)}

    def subagent_items(self) -> list[dict[str, Any]]:
        async def collect():
            owners = {"bmo_desktop:local"}
            owners.update(row['key'] for row in self.sessions.list_sessions() if row['key'].startswith('bmo_desktop:'))
            items = []
            state_names = {'done': 'concluido', 'error': 'erro', 'cancelled': 'cancelado',
                           'interrupted': 'erro', 'incomplete': 'incompleto'}
            for owner in owners:
                for task in self.agent_loop.subagents.statuses_for_session(owner, include_history=True).values():
                    data = task.as_dict()
                    items.append({'id': task.task_id, 'title': task.label, 'task': task.task_description,
                                  'status': state_names.get(task.state, 'running'), 'progress': 100 if task.state == 'done' else 0,
                                  'createdAt': int(task.created_at), 'result': task.result, 'error': task.error,
                                  'sessionKey': owner, 'source': 'nanobot-v0.4.2', 'details': data})
            return items
        return _run_async(collect())

    @staticmethod
    def channels_list() -> list[dict[str, Any]]:
        """Lista módulos de canais sem carregar dependências opcionais do Nanobot.

        A descoberta de arquivos não indica que o canal está pronto para uso.
        """
        channels_dir = Path(__file__).resolve().parent.parent / "nanobot" / "channels"
        if not channels_dir.is_dir():
            _log("channels_list_failed", error=f"Diretório ausente: {channels_dir}")
            return []

        packages = sorted(channels_dir.glob('*/manifest.py'))
        items = []
        for manifest in packages:
            name = manifest.parent.name
            if name.startswith('_'):
                continue
            items.append({'id': name, 'label': name.replace('_', ' ').title(), 'fields': [],
                          'enabled': False, 'configured': False, 'status': 'original-module'})
        return items

    def invalidate(self) -> None:
        """Reinicializa o runtime com a config atual.
        Usado quando o usuario salva nova config (API key, provider, etc).
        """
        _log("nanobot_runtime_invalidate")
        self.__class__.reset()
        # Recria com os mesmos paths
        self.__class__.initialize(
            root=self.paths.root,
            config_path=self.paths.config,
            workspace=self.paths.workspace,
            app_data=self.paths.app_data,
            env=self.paths.env,
        )

    def close(self) -> None:
        with self._chat_event_lock:
            for events in self._chat_events.values():
                for event in events:
                    event.set()
        async def shutdown():
            if hasattr(self, 'desktop_channels'):
                await self.desktop_channels.stop()
            if self._cron_service is not None:
                self._cron_service.stop()
            if self._agent_loop is not None:
                task = getattr(self, '_bus_task', None)
                if task is not None:
                    self._agent_loop.stop()
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
                else:
                    await self._agent_loop.aclose()
        if self._agent_loop is not None:
            try:
                _run_async(shutdown())
            except Exception as error:
                _log("nanobot_shutdown_failed", error=str(error))
            self._agent_loop = None
        self._initialized = False

    def status(self) -> dict[str, Any]:
        """Retorna status detalhado do runtime."""
        return {
            "available": self.is_ready,
            "ready": self.is_ready,
            "error": self._error,
            "source": str(self.paths.root),
            "config": str(self.paths.config),
            "workspace": str(self.paths.workspace),
            "toolCount": len(self.tool_names),
            "tools": self.tool_names,
            "cronStore": str(self.paths.config.parent / "cron" / "jobs.json"),
            "memoryDir": str(self.paths.workspace / "memory"),
        }
