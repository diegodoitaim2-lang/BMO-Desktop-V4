"""Voz do BMO: fala (Piper), escuta (Whisper), microfone, sons e palavra de ativacao."""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
import wave
from pathlib import Path
from typing import Any

from backend.bmo_texts import USER_VOICES_README
from backend.common import (
    _chat_busy,
    _listen_cancel,
    load_app_config,
    load_nanobot_config,
    log_event,
    windows_process_options,
)
from backend.paths import (
    APP_DATA_DIR,
    PIPER_ESPEAK,
    PIPER_EXE,
    PIPER_MODEL,
    PIPER_ROOT,
    ROOT,
    SOUNDS_ROOT,
    USER_VOICES_DIR,
    VOICE_DIR,
    WAKEWORD_MODEL,
    WHISPER_EXE,
    WHISPER_MODEL_FILES,
    WHISPER_ROOT,
)


DEFAULT_WHISPER_CONFIG = {"gpu_enabled": True, "gpu_index": 0, "model": "base", "fallback_to_cpu": True}


whisper_state_lock = threading.Lock()


last_whisper_backend = ""


last_whisper_device = ""


last_whisper_error = ""


wakeword_lock = threading.Lock()


wakeword_state: dict[str, Any] = {
    "available": False,
    "dependency": False,
    "running": False,
    "enabled": False,
    "eventId": 0,
    "model": "",
    "message": "Wake word aguardando inicializacao.",
    "lastError": "",
}


def ensure_user_voices_readme() -> None:
    readme = USER_VOICES_DIR / "LEIA-ME.txt"
    if not readme.exists():
        try:
            readme.write_text(USER_VOICES_README, encoding="utf-8")
        except OSError:
            pass


def set_wakeword_state(**fields: Any) -> None:
    with wakeword_lock:
        wakeword_state.update(fields)


def wakeword_status_snapshot() -> dict[str, Any]:
    with wakeword_lock:
        return {
            "available": WAKEWORD_MODEL.exists(),
            "dependency": wakeword_state.get("dependency", False),
            "running": wakeword_state.get("running", False),
            "enabled": wakeword_state.get("enabled", False),
            "eventId": wakeword_state.get("eventId", 0),
            "model": str(WAKEWORD_MODEL),
            "message": wakeword_state.get("message") or "Wake word aguardando inicializacao.",
            "lastError": wakeword_state.get("lastError", ""),
        }


def normalize_whisper_model(value: Any) -> str:
    selected = str(value or DEFAULT_WHISPER_CONFIG["model"]).lower()
    return selected if selected in WHISPER_MODEL_FILES else "base"


def whisper_config() -> dict[str, Any]:
    raw = load_nanobot_config().get("whisper", {})
    if not isinstance(raw, dict):
        raw = {}
    return {
        "gpu_enabled": bool(raw.get("gpu_enabled", DEFAULT_WHISPER_CONFIG["gpu_enabled"])),
        "gpu_index": int(raw.get("gpu_index", DEFAULT_WHISPER_CONFIG["gpu_index"]) or 0),
        "model": normalize_whisper_model(raw.get("model")),
        "fallback_to_cpu": bool(raw.get("fallback_to_cpu", DEFAULT_WHISPER_CONFIG["fallback_to_cpu"])),
    }


def resolve_whisper_model_path(model_name: str | None = None) -> Path:
    selected = normalize_whisper_model(model_name or whisper_config().get("model"))
    return WHISPER_ROOT / "models" / WHISPER_MODEL_FILES[selected]


def whisper_model_options() -> list[dict[str, Any]]:
    result = []
    for key, file_name in WHISPER_MODEL_FILES.items():
        path = WHISPER_ROOT / "models" / file_name
        result.append({"id": key, "label": key, "file": file_name, "path": str(path), "exists": path.exists()})
    return result


def whisper_gpu_backends() -> list[dict[str, str]]:
    release_dir = WHISPER_ROOT / "Win32" / "Release"
    backends = []
    vulkan_dir = WHISPER_ROOT / "Vulkan"
    if ((vulkan_dir / "whisper-cli.exe").is_file() and (vulkan_dir / "ggml-vulkan.dll").is_file()) or (release_dir / "ggml-vulkan.dll").is_file():
        backends.append({"id": "vulkan", "label": "Vulkan"})
    if (release_dir / "ggml-cuda.dll").exists():
        backends.append({"id": "cuda", "label": "CUDA"})
    return backends


def whisper_status() -> dict[str, Any]:
    config = whisper_config()
    with whisper_state_lock:
        last_mode = last_whisper_backend
        last_device = last_whisper_device
        last_error = last_whisper_error
    return {
        **config,
        "modelPath": str(resolve_whisper_model_path(str(config.get("model")))),
        "models": whisper_model_options(),
        "gpuCapable": bool(whisper_gpu_backends()),
        "gpuBackends": whisper_gpu_backends(),
        "runtimeMessage": "Backend de GPU instalado" if whisper_gpu_backends() else "Runtime atual do Whisper e CPU-only",
        "lastMode": last_mode,
        "lastDevice": last_device,
        "lastError": last_error,
    }


def voice_roots() -> list[Path]:
    # Ordem importa: vozes que vem com o app primeiro, depois as do usuario.
    return [PIPER_ROOT, ROOT / "runtime" / "piper", USER_VOICES_DIR, APP_DATA_DIR / "piper"]


def voice_language(path: Path) -> str:
    config = path.with_name(path.name + ".json")
    try:
        code = json.loads(config.read_text(encoding="utf-8")).get("language", {}).get("code", "")
    except (OSError, ValueError, AttributeError):
        code = ""
    code = str(code or path.name.split("-")[0]).replace("_", "-").lower()
    return "pt-BR" if code.startswith("pt") else (code.split("-")[0] or "pt-BR")


def voice_label(path: Path) -> str:
    known = {"pt_BR-faber-medium": "Faber (pt-BR)", "pt-BR-razo-medium": "Razo (pt-BR)"}
    return known.get(path.stem, path.stem.replace("_", " ").replace("-", " "))


def list_voice_models() -> list[dict[str, Any]]:
    voices = []
    seen = set()
    for root in voice_roots():
        if not root.exists():
            continue
        user_voice = root in (USER_VOICES_DIR, APP_DATA_DIR / "piper")
        for path in sorted(root.glob("*.onnx")):
            key = path.name.lower()
            if key in seen or path.stat().st_size < 1024 * 1024:
                continue
            seen.add(key)
            config_ok = path.with_name(path.name + ".json").is_file()
            voices.append({"file": path.name, "label": voice_label(path), "language": voice_language(path),
                           "path": str(path), "user": user_voice, "ready": config_ok,
                           "problem": "" if config_ok else f"Falta o arquivo {path.name}.json ao lado da voz."})
    return voices


def resolve_voice_model(voice: str) -> Path:
    # So aceita o nome de um arquivo listado; nunca caminhos (evita ../).
    wanted = Path(str(voice or "")).name.lower()
    ready = [item for item in list_voice_models() if item["ready"]]
    for item in ready:
        if item["file"].lower() == wanted:
            return Path(item["path"])
    if wanted:
        log_event("voice_not_found", voice=wanted, fallback=PIPER_MODEL.name)
    return PIPER_MODEL


def microphone_devices() -> list[dict[str, Any]]:
    try:
        import sounddevice as sd
        devices = sd.query_devices()
        return [
            {"id": index, "name": str(device.get("name", f"Microfone {index}")), "channels": int(device.get("max_input_channels", 0))}
            for index, device in enumerate(devices)
            if int(device.get("max_input_channels", 0)) > 0
        ]
    except Exception as error:
        log_event("microphone_list_failed", error=str(error))
        return []


def clean_bmo_reply(text: str) -> str:
    clean = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    clean = re.sub(r"```[A-Za-z0-9_-]*\n(.*?)```", lambda m: m.group(1).strip(), clean, flags=re.S)
    clean = re.sub(r"`([^`]+)`", r"\1", clean)
    clean = re.sub(r"\*\*(.*?)\*\*", r"\1", clean, flags=re.S)
    clean = re.sub(r"__(.*?)__", r"\1", clean, flags=re.S)
    clean = re.sub(r"(?<!\*)\*(?!\*)([^*\n]+)\*(?!\*)", r"\1", clean)
    clean = re.sub(r"^\s{0,3}#{1,6}\s*", "", clean, flags=re.M)
    clean = re.sub(r"^\s*[-*_]{3,}\s*$", "", clean, flags=re.M)
    clean = re.sub(r"^\s*[-*+]\s+", "- ", clean, flags=re.M)
    clean = re.sub(r"[ \t]{2,}", " ", clean)
    clean = re.sub(r"\n{3,}", "\n\n", clean)
    return clean.strip()


def text_for_speech(text: str) -> str:
    speech = clean_bmo_reply(text)
    speech = re.sub(r"^\s*[-\u2022]\s+", "", speech, flags=re.M)
    speech = re.sub(r"https?://\S+", "", speech)
    speech = re.sub(r"[*_`>#~|]+", "", speech)
    speech = re.sub(r"\s*\n+\s*", ". ", speech)
    speech = re.sub(r"\s{2,}", " ", speech)
    return speech.strip()


def speak_text(text: str, voice: str = "") -> dict[str, Any]:
    speech = text_for_speech(text)
    if not speech:
        raise RuntimeError("Texto vazio para falar.")
    selected = resolve_voice_model(voice)
    if not PIPER_EXE.exists() or not selected.exists():
        raise RuntimeError("Piper ou modelo de voz nao encontrado.")
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    wav_path = VOICE_DIR / "bmo_reply.wav"
    startupinfo, creationflags = windows_process_options()
    t0 = time.perf_counter()
    command = [str(PIPER_EXE), "--model", str(selected), "--output_file", str(wav_path), "--espeak_data", str(PIPER_ESPEAK), "--quiet"]
    subprocess.run(command, input=speech, text=True, encoding="utf-8", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, startupinfo=startupinfo, creationflags=creationflags, timeout=300)
    piper_ms = round((time.perf_counter() - t0) * 1000)
    audio_bytes = wav_path.stat().st_size
    # Duração estimada do áudio em ms (WAV 16-bit mono 22050Hz)
    audio_duration_ms = round((audio_bytes - 44) / (22050 * 2) * 1000) if audio_bytes > 44 else 0
    if os.name == "nt":
        import winsound
        winsound.PlaySound(str(wav_path), winsound.SND_FILENAME | winsound.SND_ASYNC)
    log_event("speak_completed", piper_ms=piper_ms, audio_bytes=audio_bytes, audio_duration_ms=audio_duration_ms, voice=selected.name)
    return {"ok": True, "audio": str(wav_path), "voice": selected.name, "durationMs": audio_duration_ms, "piperMs": piper_ms}


def select_ui_sound(kind: str, language: str = "pt-BR") -> Path | None:
    folder = {"startup": "greeting_sounds", "thinking": "thinking_sounds", "ack": "ack_sounds"}.get(kind, "ack_sounds")
    folder_path = SOUNDS_ROOT / folder
    paths = list(folder_path.glob("*.wav")) if folder_path.exists() else []
    if not paths:
        return None
    wants_pt = language.lower().startswith("pt")

    def priority(path: Path) -> tuple[int, str]:
        name = path.name.lower()
        score = 100
        if wants_pt:
            if kind == "startup" and name == "bmo_quem_quer_jogar_videogame_pt.wav":
                score = 0
            elif kind == "startup" and name == "videogames_pt.wav":
                score = 5
            elif name.endswith("_pt.wav"):
                score = 10
            elif "_en" in name or name.endswith("_en.wav"):
                score = 80
        else:
            if "_en" in name or not name.endswith("_pt.wav"):
                score = 0
            elif name.endswith("_pt.wav"):
                score = 60
        return score, name

    return sorted(paths, key=priority)[0]


def play_ui_sound(kind: str, language: str = "pt-BR") -> dict[str, Any]:
    selected = select_ui_sound(kind, language)
    if not selected:
        return {"ok": False, "message": "Som nao encontrado."}
    if os.name == "nt":
        import winsound
        winsound.PlaySound(str(selected), winsound.SND_FILENAME | winsound.SND_ASYNC)
    return {"ok": True, "path": str(selected)}


def record_microphone(seconds: float = 5.0, samplerate: int = 16000) -> Path:
    import numpy as np
    import sounddevice as sd
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    wav_path = VOICE_DIR / "input.wav"
    blocks = []
    quiet = 0
    heard = False
    _listen_cancel.clear()
    with sd.InputStream(samplerate=samplerate, channels=1, dtype="int16") as stream:
        for _ in range(int(seconds * 10)):
            block, _overflow = stream.read(samplerate // 10)
            if _listen_cancel.is_set():
                raise RuntimeError("Escuta encerrada.")
            blocks.append(block.copy())
            active = np.sqrt(np.mean(block.astype(np.float32) ** 2)) > 180
            heard = heard or active
            quiet = 0 if active else quiet + 1
            if heard and quiet >= 9:
                break
    if not heard:
        raise RuntimeError("Nenhuma fala detectada.")
    recording = np.concatenate(blocks)
    if recording is None or not recording.size or int(np.max(np.abs(recording))) < 80:
        raise RuntimeError("Nenhuma fala detectada.")
    with wave.open(str(wav_path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(samplerate)
        wav.writeframes(recording.tobytes())
    return wav_path


def run_whisper_command(command: list[str], mode: str) -> str:
    global last_whisper_backend, last_whisper_device, last_whisper_error
    startupinfo, creationflags = windows_process_options()
    try:
        result = subprocess.run(
            command, cwd=str(Path(command[0]).parent), text=True, encoding="utf-8",
            errors="replace", capture_output=True, startupinfo=startupinfo,
            creationflags=creationflags, timeout=120,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("Whisper excedeu o tempo limite.") from None
    except OSError as error:
        raise RuntimeError(f"Falha ao iniciar Whisper ({error.errno}).") from None
    if result.returncode:
        raise RuntimeError(f"Whisper falhou ({result.returncode}).")
    device = "CPU"
    if mode == "gpu":
        match = re.search(r"whisper_backend_init_gpu: using ((?:Vulkan|CUDA)([0-9]+)) backend", result.stderr)
        if not match or int(match[2]) != int(command[command.index("--device") + 1]):
            raise RuntimeError("Whisper nao confirmou o dispositivo de GPU solicitado.")
        if f"failed to initialize {match[1]} backend" in result.stderr:
            raise RuntimeError("Falha ao inicializar a GPU do Whisper.")
        device = match[1]
        if device.startswith("Vulkan"):
            adapter = re.search(r"^ggml_vulkan: " + match[2] + r" = ([^|\r\n]+)", result.stderr, re.M)
            if adapter:
                device += " - " + adapter[1].strip()
    text = result.stdout.strip()
    if not text:
        raise RuntimeError("Nenhuma fala detectada.")
    with whisper_state_lock:
        last_whisper_backend = mode
        last_whisper_device = device
        last_whisper_error = ""
    return text


def transcribe_wav(wav_path: Path, language: str = "pt") -> str:
    global last_whisper_error
    cfg = whisper_config()
    model_path = resolve_whisper_model_path(cfg["model"])
    args = ["--model", str(model_path), "--file", str(wav_path), "--language", language, "--no-timestamps"]
    try:
        if not model_path.is_file():
            raise RuntimeError("Modelo Whisper nao encontrado.")
        if cfg["gpu_enabled"]:
            try:
                if not whisper_gpu_backends():
                    raise RuntimeError("Backend de GPU do Whisper ausente.")
                gpu_cli = WHISPER_ROOT / "Vulkan" / "whisper-cli.exe"
                if not gpu_cli.is_file():
                    gpu_cli = WHISPER_EXE
                return run_whisper_command([str(gpu_cli), *args, "--device", str(cfg["gpu_index"])], "gpu")
            except RuntimeError as error:
                if not cfg["fallback_to_cpu"]:
                    raise
                log_event("whisper_gpu_failed", error=str(error))
        cpu_cli = WHISPER_EXE.with_name("whisper-cli-cpu.exe")
        if not cpu_cli.is_file():
            cpu_cli = WHISPER_EXE
        return run_whisper_command([str(cpu_cli), *args, "--no-gpu", "--no-prints"], "cpu")
    except RuntimeError as error:
        with whisper_state_lock:
            last_whisper_error = str(error)
        raise


def listen_once(seconds: float = 5.0) -> str:
    wav_path = record_microphone(seconds=seconds)
    try:
        return transcribe_wav(wav_path, "pt")
    except Exception as error:
        log_event("whisper_pt_failed", error=str(error))
        return transcribe_wav(wav_path, "en")


def test_whisper_runtime() -> dict[str, Any]:
    try:
        transcribe_wav(WHISPER_ROOT / "systems-go-16k.wav", "en")
        status = whisper_status()
        return {"ok": True, "mode": status["lastMode"], "message": f"Whisper respondeu usando {status['lastMode']}.", "whisper": status}
    except Exception as error:
        log_event("whisper_test_failed", error=str(error))
        status = whisper_status()
        return {"ok": False, "mode": status["lastMode"], "message": str(error), "whisper": status}


def wakeword_loop() -> None:
    block_size = 1280
    cooldown_until = 0.0
    consecutive_failures = 0
    while True:
        try:
            if not load_app_config().get("wakeWordEnabled", False) or _chat_busy.is_set():
                set_wakeword_state(running=False, enabled=False, message="Escuta de ativação em pausa.")
                time.sleep(1)
                continue
            if (not WAKEWORD_MODEL.exists() or WAKEWORD_MODEL.stat().st_size < 1024):
                set_wakeword_state(available=False, dependency=False, running=False, enabled=False, model=str(WAKEWORD_MODEL), message="Modelo wakeword.onnx nao encontrado.")
                log_event("wake_word_unavailable", error="model_not_found", model=str(WAKEWORD_MODEL))
                time.sleep(30)
                continue
            import numpy as np
            import sounddevice as sd
            from openwakeword.model import Model

            # Listar dispositivos de entrada validos
            all_devices = sd.query_devices()
            input_devices = [
                (idx, dev.get("name", f"Microfone {idx}"))
                for idx, dev in enumerate(all_devices)
                if int(dev.get("max_input_channels", 0)) > 0
            ]
            if not input_devices:
                msg = "Nenhum microfone encontrado. Configure um microfone no painel de Voz."
                set_wakeword_state(available=False, dependency=False, running=False, enabled=False, lastError="no_microphone", message=msg)
                log_event("wake_word_no_microphone")
                time.sleep(15)
                continue

            mic = sd.query_devices(kind="input")
            if mic is None or (isinstance(mic, dict) and mic.get("name", "").startswith("device -1")):
                msg = "Microfone nao configurado. Selecione um dispositivo no painel de Voz."
                set_wakeword_state(available=False, dependency=False, running=False, enabled=False, lastError="no_default_input", message=msg)
                log_event("wake_word_no_default_device", devices=[d[1] for d in input_devices[:5]])
                time.sleep(15)
                continue

            mic_name = mic.get("name", "microfone padrao")
            assets = WAKEWORD_MODEL.parent / "wakeword-assets"
            model = Model(wakeword_models=[str(WAKEWORD_MODEL)], inference_framework="onnx",
                          melspec_model_path=str(assets / "melspectrogram.onnx"),
                          embedding_model_path=str(assets / "embedding_model.onnx"))
            consecutive_failures = 0
            with sd.InputStream(samplerate=16000, channels=1, dtype="int16", blocksize=block_size) as stream:
                set_wakeword_state(available=True, dependency=True, running=True, enabled=True, model=str(WAKEWORD_MODEL), message=f"Escutando Hey BMO em {mic_name}.", lastError="")
                log_event("wake_word_started", model=str(WAKEWORD_MODEL), microphone=mic_name)
                while True:
                    if _chat_busy.is_set() or not load_app_config().get("wakeWordEnabled", False):
                        break
                    audio, _overflowed = stream.read(block_size)
                    prediction = model.predict(np.asarray(audio).reshape(-1))
                    score = max([float(value) for value in prediction.values()] or [0.0])
                    now = time.time()
                    if score >= 0.55 and now >= cooldown_until:
                        cooldown_until = now + 2.5
                        with wakeword_lock:
                            wakeword_state["eventId"] = int(wakeword_state.get("eventId", 0)) + 1
                        log_event("wake_word_detected", phrase="Hey BMO", score=round(score, 4))
                    time.sleep(0.1)
        except Exception as error:
            consecutive_failures += 1
            error_str = str(error)
            # Se for erro de device -1, mensagem mais amigavel
            if "-1" in error_str or "device" in error_str.lower():
                msg = "Microfone nao configurado. Selecione um microfone no painel de Voz."
            else:
                msg = f"Wake word falhou: {error_str}"
            set_wakeword_state(running=False, enabled=False, lastError=error_str, message=msg)
            log_event("wake_word_error", error=error_str, consecutive=consecutive_failures)
            sleep_time = min(5 * consecutive_failures, 60)  # backoff: 5s, 10s, 15s... ate 60s
            time.sleep(sleep_time)
