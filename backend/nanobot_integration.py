"""
nanobot_integration.py — Integracao total do BMO com o NanobotRuntime.

Usa o AgentLoop real do Nanobot como unico motor de processamento,
com skills, memorias e ferramentas completas.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any


def _log(event: str, **fields: Any) -> None:
    try:
        sys.stderr.write(json.dumps({"event": event, **fields}, ensure_ascii=False, default=str) + "\n")
    except Exception:
        pass


# ============================================================
# Estado do NanobotRuntime
# ============================================================

_runtime = None
_runtime_lock = threading.Lock()
_runtime_initialized = False
_runtime_error = ""
_runtime_started = False
_stream = threading.local()


@contextmanager
def streaming(delta, cancel):
    _stream.delta, _stream.cancel = delta, cancel
    try:
        yield
    finally:
        _stream.delta, _stream.cancel = None, None


def check_stream_cancelled():
    event = getattr(_stream, 'cancel', None)
    if event is not None and event.is_set():
        raise RuntimeError('Conversa cancelada.')


def is_runtime_ready() -> bool:
    global _runtime_initialized, _runtime_started
    return _runtime_initialized and _runtime_started


def features(payload: dict[str, Any]) -> dict[str, Any]:
    if not is_runtime_ready() and not initialize_runtime():
        return {'ok': False, 'error': 'Configure o provedor de IA para iniciar os recursos.', 'detail': _runtime_error}
    return _runtime.features.handle(payload)


def runtime_status() -> dict[str, Any]:
    global _runtime_initialized, _runtime_started, _runtime_error
    with _runtime_lock:
        return {
            "ready": _runtime_initialized and _runtime_started,
            "started": _runtime_started,
            "error": _runtime_error,
            "tools": list(_runtime.tool_names) if _runtime is not None and hasattr(_runtime, 'tool_names') and _runtime_initialized else [],
        }


# Ferramentas do BMO entregues ao cerebro a cada (re)inicializacao.
_bmo_tool_factories: list = []


def add_bmo_tool(factory) -> None:
    """Registra uma fabrica de ferramenta; aplica ja se o motor estiver pronto."""
    _bmo_tool_factories.append(factory)
    if _runtime is not None and _runtime_started:
        _register_bmo_tools(_runtime)


def _register_bmo_tools(runtime) -> None:
    for factory in _bmo_tool_factories:
        try:
            runtime.registry.register(factory())
        except Exception as e:
            _log("bmo_tool_register_failed", error=str(e))


def initialize_runtime() -> bool:
    """Tenta inicializar o NanobotRuntime. Retorna True se funcionou."""
    global _runtime, _runtime_initialized, _runtime_started, _runtime_error
    
    with _runtime_lock:
        if _runtime_initialized and _runtime_started:
            return True
        
        try:
            # Garantir que o diretório pai (raiz do projeto) esteja no sys.path
            _root = _find_root()
            if str(_root) not in sys.path:
                sys.path.insert(0, str(_root))
            from backend import nanobot_runtime as nr
            
            # Descobrir paths como o bmo_backend faz
            root = _find_root()
            app_data = Path(os.environ.get("BMO_HOME", str(Path.home() / ".bmo")))
            # Priorizar a configuracao persistida pelo usuario, quando existir.
            runtime_config = app_data / "config" / "nanobot_runtime_config.json"
            saved_config = app_data / "config" / "nanobot_config.json"
            config_path = next((p for p in (runtime_config, saved_config, root / "config" / "nanobot_config.json") if p.is_file()), root / "config" / "nanobot_config.json")
            workspace = app_data / "workspace"
            
            # Pegar env vars do sistema (API keys)
            from backend.secret_store import SecretStore
            env = SecretStore(root / "config" / "secrets.env").load(migrate=False)
            env.update(SecretStore(app_data / "config" / "secrets.env").load())

            # Também pegar do ambiente real
            for key in ["OPENROUTER_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"]:
                val = os.environ.get(key) or env.get(key)
                if val:
                    os.environ[key] = val
                    env[key] = val
            
            _log("nanobot_integration_initializing", config=str(config_path))
            
            # Inicializar
            nr.NanobotRuntime.reset()  # Garantir estado limpo
            _runtime = nr.NanobotRuntime.initialize(
                root=root,
                config_path=config_path,
                workspace=workspace,
                app_data=app_data,
                env=env,
            )
            
            if _runtime.is_ready:
                _runtime_initialized = True
                _runtime_started = True
                _runtime_error = ""
                _register_bmo_tools(_runtime)
                tools = _runtime.tool_names
                _log("nanobot_integration_ok", tools_count=len(tools))
                return True
            else:
                _runtime_error = _runtime.error
                _runtime_initialized = False
                _runtime_started = False
                _log("nanobot_integration_not_ready", error=_runtime_error)
                return False
                
        except Exception as e:
            _runtime_error = str(e)
            _runtime_initialized = False
            _runtime_started = False
            _log("nanobot_integration_failed", error=str(e))
            return False


def _find_root() -> Path:
    """Encontra a raiz do projeto (mesma lógica do bmo_backend.app_root)."""
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        resource_dir = exe_dir.parent if exe_dir.name.lower() == "bmo_backend" else exe_dir
        if (resource_dir / "config").exists() or (resource_dir / "piper").exists() or (resource_dir / "wakeword.onnx").exists():
            return resource_dir
        return exe_dir
    # Em dev, sobe um nível de backend/
    return Path(__file__).resolve().parents[1]


# ============================================================
# Função principal de chat — usa Nanobot se disponível
# ============================================================

def chat(message: str, session_id: str | None = None, language: str = "pt-BR") -> str | None:
    """Tenta responder com NanobotRuntime. Retorna None se falhar (fallback para motor antigo)."""
    global _runtime, _runtime_initialized, _runtime_started
    
    if not _runtime_initialized or not _runtime_started:
        # Tenta inicializar na primeira chamada
        ok = initialize_runtime()
        if not ok:
            _log("nanobot_integration_skipped", reason="init_failed", error=_runtime_error)
            raise RuntimeError(f"Falha ao iniciar o Nanobot: {_runtime_error}")
    
    try:
        sk = f"bmo_desktop:{session_id or 'local'}"
        delta = getattr(_stream, 'delta', None)
        if delta is not None:
            reply = _runtime.chat(message, session_key=sk, on_delta=delta, cancel_event=getattr(_stream, 'cancel', None))
        else:
            reply = _runtime.chat(message, session_key=sk)
        if reply:
            return reply
        _log("nanobot_integration_empty_reply")
        return None
    except Exception as e:
        _log("nanobot_integration_chat_failed", error=str(e))
        raise


# ============================================================
# Ferramentas — expõe tools do Nanobot
# ============================================================

def tool_definitions() -> list[dict[str, Any]]:
    """Retorna definições de tools do NanobotRuntime."""
    if not _runtime_initialized or not _runtime_started or _runtime is None:
        # Se não iniciou, tenta
        ok = initialize_runtime()
        if not ok:
            return []
    try:
        return _runtime.definitions()
    except Exception:
        return []


def execute_tool(name: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Executa tool no NanobotRuntime. Retorna None se falhar."""
    if not _runtime_initialized or not _runtime_started or _runtime is None:
        return None
    try:
        return _runtime.execute_tool(name, params or {})
    except Exception as error:
        _log("nanobot_tool_failed", tool=name, error=str(error))
        return {"ok": False, "error": str(error)}


def tool_names() -> list[str]:
    """Lista nomes das tools disponíveis."""
    if not _runtime_initialized or not _runtime_started or _runtime is None:
        return []
    try:
        return _runtime.tool_names
    except Exception:
        return []


def delete_session(session_id: str) -> bool:
    if not is_runtime_ready() and not initialize_runtime():
        return False
    try:
        _runtime.delete_session(session_id)
        return True
    except Exception as error:
        _log("nanobot_session_delete_failed", error=str(error))
        return False


def subagent_items() -> list[dict[str, Any]]:
    if not is_runtime_ready():
        return []
    return _runtime.subagent_items()


def clear_conversations() -> bool:
    if not is_runtime_ready() and not initialize_runtime():
        return False
    try:
        return _runtime.clear_conversations()
    except Exception as error:
        _log('nanobot_history_clear_failed', error=str(error))
        return False


def control_subagent(action: str, task_id: str, owner: str, message: str = '') -> dict[str, Any]:
    if not is_runtime_ready():
        return {'ok': False, 'error': 'Motor indisponivel.'}
    params = {'action': action, 'task_id': task_id}
    if action == 'send':
        params['message'] = message
    return _runtime.execute_tool('subagent', params, session_key=owner)


def tool_info(name: str) -> dict[str, Any]:
    """Retorna info detalhada de uma tool específica."""
    if not _runtime_initialized or not _runtime_started or _runtime is None:
        return {"ok": False, "error": "NanobotRuntime not initialized"}
    try:
        return _runtime.tool_info(name)
    except Exception as e:
        return {"ok": False, "error": str(e)}


def memory_payload() -> dict[str, Any]:
    """Retorna memória carregada do NanobotRuntime (mesma instância)."""
    if not _runtime_initialized or not _runtime_started or _runtime is None:
        return {"ok": False, "error": "NanobotRuntime not initialized"}
    try:
        return _runtime.memory_payload()
    except Exception as e:
        return {"ok": False, "error": str(e)}


def append_history(text: str, session_key: str | None = None) -> dict[str, Any]:
    """Adiciona ao histórico via mesma instância do NanobotRuntime."""
    if not _runtime_initialized or not _runtime_started or _runtime is None:
        return {"ok": False, "error": "NanobotRuntime not initialized"}
    try:
        return _runtime.append_history(text, session_key=session_key)
    except Exception as e:
        return {"ok": False, "error": str(e)}


def spawn_subagent(task: str, label: str | None = None) -> dict[str, Any]:
    """Cria subagente via mesma instância do NanobotRuntime."""
    if not _runtime_initialized or not _runtime_started or _runtime is None:
        return {"ok": False, "error": "NanobotRuntime not initialized"}
    try:
        return _runtime.spawn_subagent(task=task, label=label)
    except Exception as e:
        return {"ok": False, "error": str(e)}


def channels_list() -> list[dict[str, Any]]:
    """Lista canais disponíveis (leve, sem runtime)."""
    from backend import nanobot_runtime as nr
    return nr.NanobotRuntime.channels_list()


def invalidate_runtime() -> None:
    """Reinicializa o NanobotRuntime com a config atual."""
    global _runtime_initialized, _runtime_started, _runtime_error
    global _runtime
    with _runtime_lock:
        if _runtime is not None:
            try:
                _runtime.invalidate()
                # Re-obter referencia apos reinicializacao
                from backend import nanobot_runtime as nr
                _runtime = nr.NanobotRuntime.get_instance()
                if _runtime.is_ready:
                    _runtime_initialized = True
                    _runtime_started = True
                    _runtime_error = ""
                    _register_bmo_tools(_runtime)
                    _log("nanobot_integration_invalidated_ok")
                else:
                    _runtime_initialized = False
                    _runtime_started = False
                    _runtime_error = _runtime.error
                    _log("nanobot_integration_invalidated_not_ready")
            except Exception as e:
                _runtime_initialized = False
                _runtime_started = False
                _runtime_error = str(e)
                _log("nanobot_integration_invalidate_failed", error=str(e))
