"""Configuracoes da IA: provedor, modelo, chaves e teste de conexao."""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import nanobot_integration
from nanobot.providers.registry import PROVIDERS

from backend.audio import DEFAULT_WHISPER_CONFIG, whisper_status
from backend.common import (
    load_app_config,
    load_json,
    load_nanobot_config,
    log_event,
    write_app_config,
    write_json,
    write_nanobot_configs,
)
from backend.home_setup import ensure_bmo_home_layout
from backend.paths import (
    APP_DATA_DIR,
    BMO_HOME,
    CONFIG_DIR,
    MEMORY_DIR,
    NANOBOT_CONFIG,
    NANOBOT_RUNTIME_CONFIG,
    PIPER_EXE,
    PIPER_ROOT,
    ROOT,
    RUNTIME_CONFIG,
    RUNTIME_WORKSPACE,
    SOUNDS_ROOT,
    USER_VOICES_DIR,
    WAKEWORD_MODEL,
    WHISPER_EXE,
)
from backend.secret_store import SecretStore, load_env_file


PROVIDER_ENV_KEYS = {
    "openrouter": "OPENROUTER_API_KEY",
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "custom": "CUSTOM_API_KEY",
}
for spec in PROVIDERS:
    if spec.env_key and not spec.is_oauth:
        PROVIDER_ENV_KEYS.setdefault(spec.name, spec.env_key)


def sanitize_provider_config(provider: str, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        return {}
    allowed = {
        "apiKey", "api_key", "apiBase", "api_base", "api",
        "extraHeaders", "extra_headers", "extraBody", "extra_body",
    }
    if provider == "bedrock":
        allowed.update({"region", "profile"})
    clean = {key: value for key, value in payload.items() if key in allowed}
    for field in ("apiKey", "api_key"):
        value = clean.get(field)
        if isinstance(value, str) and value.startswith("${") and value.endswith("}") and not os.environ.get(value[2:-1]):
            clean.pop(field)
    legacy = payload.get("apiType", payload.get("api_type", "auto"))
    if provider == "openai" and "api" not in clean and legacy in ("chat_completions", "responses"):
        clean["api"] = {"supported_apis": [legacy], "preferred_api": legacy}
    return clean


def sanitize_nanobot_runtime_config(config: dict[str, Any]) -> dict[str, Any]:
    """Keep only fields accepted by Nanobot's official Pydantic Config."""
    allowed_top = {"agents", "channels", "providers", "api", "gateway", "tools", "modelPresets", "model_presets"}
    clean = {key: value for key, value in config.items() if key in allowed_top}
    providers = clean.get("providers")
    if isinstance(providers, dict):
        clean["providers"] = {
            str(name): sanitize_provider_config(str(name), value)
            for name, value in providers.items()
            if isinstance(value, dict)
        }
    return clean


def masked(value: str) -> str:
    if not value:
        return ""
    return "*" * len(value) if len(value) <= 12 else f"{value[:8]}...{value[-6:]}"


def normalize_secret_value(value: str) -> str:
    clean = value.strip().strip('"').strip("'")
    if clean.startswith("-sk-"):
        clean = clean[1:]
    if clean.startswith("- ") or clean.startswith("* "):
        clean = clean[2:].strip()
    return clean


def split_secret_values(value: str) -> list[str]:
    result = []
    for item in value.replace("\n", ",").replace(";", ",").split(","):
        clean = normalize_secret_value(item)
        if clean:
            result.append(clean)
    return result


def provider_secret_values(provider: str) -> list[str]:
    env_key = PROVIDER_ENV_KEYS.get(provider, "")
    if not env_key:
        return []
    secrets: dict[str, str] = {}
    # CORRECAO: a chave salva pelo usuario em .bmo/config/secrets.env tem
    # prioridade. O arquivo em ROOT/config/secrets.env (empacotado no exe)
    # so e usado como fallback quando o usuario nunca configurou nada, e
    # NUNCA em build empacotado (sys.frozen) para evitar usar uma chave
    # antiga vazada no instalador.
    if not getattr(sys, "frozen", False):
        secrets.update(SecretStore(ROOT / "config" / "secrets.env").load(migrate=False))
    user_secrets = load_env_file(APP_DATA_DIR / "config" / "secrets.env")
    secrets.update(user_secrets)
    values = split_secret_values(secrets.get(env_key, ""))
    values.extend(split_secret_values(secrets.get(f"{env_key}S", "")))
    for index in range(1, 11):
        values.extend(split_secret_values(secrets.get(f"{env_key}_{index}", "")))
    deduped = []
    seen = set()
    for value in values:
        if value not in seen:
            seen.add(value)
            deduped.append(value)
    return deduped


def active_provider() -> str:
    defaults = load_nanobot_config().get("agents", {}).get("defaults", {})
    return str(defaults.get("provider") or "openrouter").lower()


def active_model() -> str:
    defaults = load_nanobot_config().get("agents", {}).get("defaults", {})
    return str(defaults.get("model") or "nvidia/nemotron-3-ultra-550b-a55b:free")


def current_settings() -> dict[str, Any]:
    app_config = load_app_config()
    nanobot_config = load_nanobot_config()
    defaults = nanobot_config.get("agents", {}).get("defaults", {})
    providers_config = nanobot_config.get("providers", {})
    providers = {}
    for spec in PROVIDERS:
        provider = spec.name
        api_keys = provider_secret_values(provider)
        provider_config = providers_config.get(provider, {}) if isinstance(providers_config, dict) else {}
        providers[provider] = {
            "oauth": spec.is_oauth,
            "local": spec.is_local,
            "endpointHint": spec.default_api_base or "",
            "models": [entry.id for entry in spec.builtin_models],
            "hasKey": bool(api_keys),
            "maskedKey": masked(api_keys[0]) if api_keys else "",
            "keyCount": len(api_keys),
            "apiBase": provider_config.get("apiBase") or provider_config.get("baseUrl") or "",
        }
    return {
        "app": app_config,
        "nanobot": {
            "provider": defaults.get("provider", "openrouter"),
            "model": defaults.get("model", "nvidia/nemotron-3-ultra-550b-a55b:free"),
            "temperature": defaults.get("temperature", 0.7),
            "maxTokens": defaults.get("maxTokens", 4096),
            "contextWindowTokens": defaults.get("contextWindowTokens", 8192),
            "reasoningEffort": defaults.get("reasoningEffort", "medium"),
            "api": nanobot_config.get("api", {}),
        },
        "providers": providers,
        "whisper": whisper_status(),
        "paths": {
            "root": str(ROOT),
            "appData": str(APP_DATA_DIR),
            "config": str(CONFIG_DIR),
            "memory": str(MEMORY_DIR),
            "workspace": str(RUNTIME_WORKSPACE),
            "voices": str(USER_VOICES_DIR),
            "bundledVoices": str(PIPER_ROOT),
            "sounds": str(SOUNDS_ROOT),
            "piper": str(PIPER_EXE),
            "whisper": str(WHISPER_EXE),
            "wakeword": str(WAKEWORD_MODEL),
        },
    }


def update_settings(payload: dict[str, Any]) -> dict[str, Any]:
    app_config = load_app_config()
    root_config = load_json(NANOBOT_CONFIG, {})
    runtime_config = load_nanobot_config()
    if isinstance(payload.get("app"), dict):
        for key, value in payload["app"].items():
            if isinstance(value, dict) and isinstance(app_config.get(key), dict):
                app_config[key].update(value)
            else:
                app_config[key] = value
        write_app_config(app_config)
    if isinstance(payload.get("nanobot"), dict):
        for target in [root_config.setdefault("agents", {}).setdefault("defaults", {}), runtime_config.setdefault("agents", {}).setdefault("defaults", {})]:
            if payload["nanobot"].get("provider"):
                target["provider"] = str(payload["nanobot"]["provider"]).lower()
            if payload["nanobot"].get("model"):
                target["model"] = str(payload["nanobot"]["model"])
    if isinstance(payload.get("whisper"), dict):
        for target in [root_config.setdefault("whisper", dict(DEFAULT_WHISPER_CONFIG)), runtime_config.setdefault("whisper", dict(DEFAULT_WHISPER_CONFIG))]:
            for key in ("gpu_enabled", "gpu_index", "model", "fallback_to_cpu"):
                if key in payload["whisper"]:
                    target[key] = payload["whisper"][key]
    if isinstance(payload.get("providers"), dict):
        runtime_secrets_path = APP_DATA_DIR / "config" / "secrets.env"
        runtime_secrets = {}
        root_providers = root_config.setdefault("providers", {})
        runtime_providers = runtime_config.setdefault("providers", {})
        for provider, values in payload["providers"].items():
            if not isinstance(values, dict):
                continue
            provider_key = str(provider).lower()
            env_key = PROVIDER_ENV_KEYS.get(provider_key)
            root_target = root_providers.setdefault(provider_key, {})
            runtime_target = runtime_providers.setdefault(provider_key, {})
            if values.get("apiBase"):
                root_target["apiBase"] = str(values["apiBase"]).strip()
                runtime_target["apiBase"] = str(values["apiBase"]).strip()
            secret_value = values.get("apiKey", values.get("api_key", ""))
            if env_key and str(secret_value).strip():
                keys = split_secret_values(str(secret_value))
                if keys:
                    runtime_secrets[env_key] = keys[0]
                    if len(keys) > 1:
                        runtime_secrets[f"{env_key}S"] = ",".join(keys)
                    else:
                        runtime_secrets[f"{env_key}S"] = ""
                    root_target["apiKey"] = f"${{{env_key}}}"
                    runtime_target["apiKey"] = f"${{{env_key}}}"
                    runtime_target["api_key"] = f"${{{env_key}}}"
        if runtime_secrets:
            SecretStore(runtime_secrets_path).update(runtime_secrets)
        # Propaga imediatamente para os env vars do processo
        for env_k, env_v in runtime_secrets.items():
            if env_v:
                os.environ[env_k] = env_v
            else:
                os.environ.pop(env_k, None)
    write_nanobot_configs(root_config, runtime_config)
    ensure_runtime_config()
    # Invalida o runtime do nanobot para recarregar com a nova chave
    nanobot_integration.invalidate_runtime()
    return current_settings()


def request_json(url: str, payload: dict[str, Any] | None = None, timeout: float = 6, headers: dict[str, str] | None = None) -> dict[str, Any]:
    data = None
    request_headers = {"Accept": "application/json"}
    if headers:
        request_headers.update(headers)
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=request_headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read().decode("utf-8", errors="replace")
        return json.loads(raw) if raw else {}


def friendly_http_error(error: urllib.error.HTTPError) -> str:
    detail = error.read().decode("utf-8", errors="replace")
    if error.code in {401, 403}:
        return "Chave invalida ou sem permissao para esse provedor."
    if error.code in {502, 503, 504}:
        return "Modelo temporariamente indisponivel no provedor."
    return f"Erro {error.code}: {detail[:260]}"


def ensure_runtime_config() -> Path:
    from migration_backup import prepare_upgrade_backup
    prepare_upgrade_backup(BMO_HOME)
    ensure_bmo_home_layout()
    config = load_nanobot_config()
    defaults = config.setdefault("agents", {}).setdefault("defaults", {})
    if not defaults.get("provider") or str(defaults.get("provider")).lower() in {"none", "null"}:
        defaults["provider"] = "openrouter"
    if not defaults.get("model"):
        defaults["model"] = "nvidia/nemotron-3-ultra-550b-a55b:free"
    # Builds antigos gravaram deepseek com o modelo gratuito do OpenRouter.
    # Essa combinacao nunca funciona; repara so ela, sem tocar escolhas validas.
    if (str(defaults.get("provider")).lower() == "deepseek"
            and defaults.get("model") == "nvidia/nemotron-3-ultra-550b-a55b:free"
            and not provider_secret_values("deepseek")):
        defaults["provider"] = "openrouter"
        log_event("default_provider_repaired", previous="deepseek", provider="openrouter")
    # Usar variavel ${BMO_HOME} em vez de caminho fixo para builds distribuiveis
    defaults["workspace"] = "${BMO_HOME}/workspace"
    write_json(RUNTIME_CONFIG, config)
    write_json(NANOBOT_RUNTIME_CONFIG, sanitize_nanobot_runtime_config(config))
    os.environ["NANOBOT_CONFIG_PATH"] = str(NANOBOT_RUNTIME_CONFIG)
    return NANOBOT_RUNTIME_CONFIG


def provider_test_result(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload or {}
    provider = str(payload.get("provider") or active_provider()).lower()
    model = str(payload.get("model") or active_model())
    keys = split_secret_values(str(payload.get("apiKey") or "")) or provider_secret_values(provider)
    spec = next((item for item in PROVIDERS if item.name == provider), None)
    if spec is None:
        return {"ok": False, "message": "Provedor desconhecido."}
    if spec.is_local:
        try:
            saved = load_nanobot_config().get("providers", {}).get(provider, {})
            base = str(payload.get("apiBase") or saved.get("apiBase") or saved.get("baseUrl") or spec.default_api_base).rstrip("/")
            if not base.startswith(("http://", "https://")):
                return {"ok": False, "message": "Informe um endereço HTTP ou HTTPS para o Ollama."}
            import httpx
            response = httpx.get(base.removesuffix("/v1") + "/v1/models", timeout=3, trust_env=False)
            response.raise_for_status()
            models = response.json()
            if not isinstance(models.get("data"), list):
                return {"ok": False, "message": "O endereço configurado não retornou a lista de modelos."}
            return {"ok": True, "message": f"{spec.label}: catálogo acessível."}
        except Exception as error:
            log_event("provider_test_local_failed", error=type(error).__name__)
            return {"ok": False, "message": f"Não foi possível acessar {spec.label} no endereço configurado."}
    if provider not in {"openrouter", "openai"}:
        if spec.is_transcription_only:
            return {"ok": False, "message": "Este provedor oferece transcrição. O teste de chat não se aplica."}
        try:
            import asyncio
            from nanobot.config.loader import load_config, resolve_config_env_vars
            from nanobot.config.schema import ModelPresetConfig
            from nanobot.providers.factory import _make_provider_core
            cfg = resolve_config_env_vars(load_config(NANOBOT_RUNTIME_CONFIG))
            pc = getattr(cfg.providers, provider)
            if keys:
                pc.api_key = keys[0]
            if payload.get("apiBase"):
                pc.api_base = str(payload["apiBase"]).strip()
            client = _make_provider_core(cfg, preset=ModelPresetConfig(model=model, provider=provider))
            reply = asyncio.run(client.chat(messages=[{"role":"user","content":"Responda OK."}], model=model, max_tokens=32))
            ok = bool(reply.content) and reply.finish_reason != "error"
            return {"ok": ok, "message": "Conexão confirmada." if ok else "O modelo recusou o teste. Confira o login e o identificador do modelo."}
        except Exception as exc:
            return {"ok": False, "message": f"Falha em {spec.label} ({type(exc).__name__}). Confira autenticação, modelo e endpoint."}
    if not keys:
        return {"ok": False, "message": f"Chave de API ausente para {provider}."}
    try:
        endpoint = "https://openrouter.ai/api/v1/chat/completions" if provider == "openrouter" else "https://api.openai.com/v1/chat/completions"
        result = request_json(endpoint, {"model": model, "messages": [{"role": "user", "content": "Responda OK."}], "max_tokens": 32}, timeout=60, headers={"Authorization": f"Bearer {keys[0]}"})
        if not result.get("choices"):
            raise RuntimeError("O provedor respondeu sem uma resposta para o modelo selecionado.")
        return {"ok": True, "message": "Conexao OK."}
    except urllib.error.HTTPError as error:
        message = friendly_http_error(error)
        log_event("provider_test_http_failed", provider=provider, model=model, error=message)
        return {"ok": False, "message": message}
    except Exception as error:
        log_event("provider_test_failed", provider=provider, model=model, error=str(error))
        return {"ok": False, "message": str(error)}
