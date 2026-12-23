#!/usr/bin/env python3
"""Shared ASR accelerator detection, backend registry, and config helpers."""

from __future__ import annotations

import importlib.util
import json
import os
import platform
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Callable


DEFAULT_ASR_CONFIG_PATH = Path(__file__).with_name("asr_defaults.json")
DEFAULT_ASR_MODELS: dict[str, str] = {
    "qwen3-asr": "Qwen/Qwen3-ASR-0.6B",
    "faster-whisper": "base",
    "openai-whisper": "base",
    "funasr": "iic/SenseVoiceSmall",
    "mlx-whisper": "mlx-community/whisper-large-v3-turbo",
}
DEFAULT_MLX_WHISPER_MODEL_ALIASES: dict[str, str] = {
    "tiny": "mlx-community/whisper-tiny",
    "tiny.en": "mlx-community/whisper-tiny.en-mlx",
    "base": "mlx-community/whisper-base-mlx",
    "base.en": "mlx-community/whisper-base.en-mlx",
    "small": "mlx-community/whisper-small-mlx",
    "small.en": "mlx-community/whisper-small.en-mlx",
    "medium": "mlx-community/whisper-medium-mlx",
    "medium.en": "mlx-community/whisper-medium.en-mlx",
    "large": "mlx-community/whisper-large-v3-mlx",
    "large-v3": "mlx-community/whisper-large-v3-mlx",
    "large-v3-turbo": "mlx-community/whisper-large-v3-turbo",
    "turbo": "mlx-community/whisper-large-v3-turbo",
}
DEFAULT_QWEN_MODEL = DEFAULT_ASR_MODELS["qwen3-asr"]

ASR_BACKEND_ALIASES: dict[str, str] = {
    "whisper": "openai-whisper",
    "openai": "openai-whisper",
    "openai-whisper": "openai-whisper",
    "faster": "faster-whisper",
    "faster-whisper": "faster-whisper",
    "mlx": "mlx-whisper",
    "mlx-whisper": "mlx-whisper",
    "mlx_whisper": "mlx-whisper",
    "funasr": "funasr",
    "sensevoice": "funasr",
    "qwen": "qwen3-asr",
    "qwen3": "qwen3-asr",
    "qwen3-asr": "qwen3-asr",
    "auto": "auto",
}

BACKEND_SPECS: dict[str, dict[str, Any]] = {
    "qwen3-asr": {
        "label": "Qwen3-ASR",
        "devices": ("cuda", "cpu"),
        "model_env_vars": ("RIMAGINATION_QWEN_MODEL", "BILI_NOTE_QWEN_MODEL"),
        "module": "qwen_asr",
        "whisper_family": False,
    },
    "mlx-whisper": {
        "label": "mlx-whisper",
        "devices": ("mps",),
        "model_env_vars": ("RIMAGINATION_MLX_WHISPER_MODEL", "BILI_NOTE_MLX_WHISPER_MODEL"),
        "module": "mlx_whisper",
        "cli": "mlx_whisper",
        "whisper_family": True,
    },
    "faster-whisper": {
        "label": "faster-whisper",
        "devices": ("cuda", "cpu"),
        "model_env_vars": ("RIMAGINATION_FASTER_WHISPER_MODEL", "BILI_NOTE_FASTER_WHISPER_MODEL"),
        "module": "faster_whisper",
        "whisper_family": True,
    },
    "openai-whisper": {
        "label": "openai-whisper",
        "devices": ("cuda", "cpu"),
        "model_env_vars": (
            "RIMAGINATION_OPENAI_WHISPER_MODEL",
            "BILI_NOTE_OPENAI_WHISPER_MODEL",
            "BILI_NOTE_WHISPER_MODEL",
        ),
        "module": "whisper",
        "whisper_family": True,
    },
    "funasr": {
        "label": "FunASR / SenseVoice",
        "devices": ("cuda", "cpu"),
        "model_env_vars": ("RIMAGINATION_FUNASR_MODEL", "BILI_NOTE_FUNASR_MODEL"),
        "module": "funasr",
        "whisper_family": False,
    },
}

ASR_AUTO_PRIORITY: dict[tuple[str, str], tuple[str, ...]] = {
    ("darwin", "mps"): ("mlx-whisper", "faster-whisper", "openai-whisper", "funasr"),
}
DEFAULT_ASR_AUTO_PRIORITY: tuple[str, ...] = ("faster-whisper", "openai-whisper", "funasr")

RUNTIME_WHISPER_RECOMMENDATIONS: dict[tuple[str, str], str] = {
    ("darwin", "mps"): (
        "On macOS (darwin + mps), install mlx-whisper (`uv tool install mlx-whisper` or "
        "`python -m pip install mlx-whisper`), faster-whisper, or openai-whisper for local Whisper transcription."
    ),
}
DEFAULT_WHISPER_RECOMMENDATION = (
    "Install faster-whisper or openai-whisper when you need foreign-language video transcription."
)

LANGUAGE_ALIASES: dict[str, str] = {
    "zh": "zh",
    "zh-cn": "zh",
    "zh_cn": "zh",
    "zh-hans": "zh",
    "zh_hans": "zh",
    "zh-hant": "zh",
    "zh_hant": "zh",
    "zh-tw": "zh",
    "zh_tw": "zh",
    "cn": "zh",
    "chinese": "zh",
    "mandarin": "zh",
    "en": "en",
    "en-us": "en",
    "en_us": "en",
    "en-gb": "en",
    "en_gb": "en",
    "english": "en",
    "it": "it",
    "it-it": "it",
    "it_it": "it",
    "italian": "it",
    "ja": "ja",
    "ja-jp": "ja",
    "ja_jp": "ja",
    "jp": "ja",
    "japanese": "ja",
    "fr": "fr",
    "fr-fr": "fr",
    "fr_fr": "fr",
    "french": "fr",
    "ko": "ko",
    "ko-kr": "ko",
    "ko_kr": "ko",
    "kr": "ko",
    "korean": "ko",
    "de": "de",
    "de-de": "de",
    "de_de": "de",
    "german": "de",
    "es": "es",
    "es-es": "es",
    "es_es": "es",
    "spanish": "es",
}


def shared_cache_dir() -> Path:
    return Path(os.environ.get("RIMAGINATION_NOTE_CACHE", Path.home() / ".cache" / "rimagination-notes")).expanduser()


def _merge_asr_config(target: dict[str, dict[str, str]], path: Path, *, required: bool = False) -> None:
    if not path.is_file():
        if required:
            raise FileNotFoundError(f"ASR config file not found: {path}")
        return
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        if required:
            raise ValueError(f"Invalid ASR config file {path}: {exc}") from exc
        return
    if not isinstance(payload, dict):
        if required:
            raise ValueError(f"Invalid ASR config file {path}: expected a JSON object")
        return
    default_models = payload.get("default_models")
    if isinstance(default_models, dict):
        for key, value in default_models.items():
            if isinstance(key, str) and isinstance(value, str) and value.strip():
                target["default_models"][key.strip().lower()] = value.strip()
    elif required and default_models is not None:
        raise ValueError(f"Invalid ASR config file {path}: 'default_models' must be a JSON object")
    aliases = payload.get("mlx_whisper_model_aliases")
    if isinstance(aliases, dict):
        for key, value in aliases.items():
            if isinstance(key, str) and isinstance(value, str) and value.strip():
                target["mlx_whisper_model_aliases"][key.strip().lower()] = value.strip()
    elif required and aliases is not None:
        raise ValueError(f"Invalid ASR config file {path}: 'mlx_whisper_model_aliases' must be a JSON object")


def load_asr_config(config_path: str | Path | None = None) -> dict[str, dict[str, str]]:
    config: dict[str, dict[str, str]] = {
        "default_models": dict(DEFAULT_ASR_MODELS),
        "mlx_whisper_model_aliases": dict(DEFAULT_MLX_WHISPER_MODEL_ALIASES),
    }
    _merge_asr_config(config, DEFAULT_ASR_CONFIG_PATH, required=False)
    _merge_asr_config(config, shared_cache_dir() / "asr_config.json", required=False)
    env_config = os.environ.get("RIMAGINATION_ASR_CONFIG") or os.environ.get("BILI_NOTE_ASR_CONFIG")
    if env_config:
        _merge_asr_config(config, Path(env_config).expanduser(), required=True)
    if config_path:
        _merge_asr_config(config, Path(config_path).expanduser(), required=True)
    return config


def is_chinese_language(value: str | None) -> bool:
    key = (value or "").strip().lower()
    return key in {"", "zh", "zh-cn", "zh_cn", "cn", "chinese", "mandarin"}


def normalize_whisper_language(value: str | None) -> str | None:
    key = (value or "").strip().lower()
    if key in {"", "auto", "none"}:
        return None
    if key in LANGUAGE_ALIASES:
        return LANGUAGE_ALIASES[key]
    if "-" in key or "_" in key:
        return re.split(r"[-_]", key, maxsplit=1)[0]
    return key


mlx_whisper_language = normalize_whisper_language


def detect_device(
    device: str = "auto",
    backend: str | None = None,
    *,
    find_spec: Callable[[str], object | None] = importlib.util.find_spec,
    runtime: dict[str, str] | None = None,
) -> str:
    if device != "auto":
        return device
    if runtime is not None:
        raw_device = runtime["device"]
    else:
        raw_device = ""
        try:
            has_torch = find_spec("torch") is not None
        except Exception:
            has_torch = False
        if has_torch:
            try:
                import torch  # type: ignore

                if torch.cuda.is_available():
                    raw_device = "cuda"
                else:
                    mps = getattr(getattr(torch, "backends", None), "mps", None)
                    if mps is not None and mps.is_available():
                        raw_device = "mps"
            except Exception:
                raw_device = ""
        if not raw_device:
            if platform.system().lower() == "darwin" and platform.machine().lower() in {"arm64", "aarch64"}:
                raw_device = "mps"
            else:
                raw_device = "cpu"
    if backend is None:
        return raw_device
    spec = BACKEND_SPECS.get(backend)
    supported = spec["devices"] if spec else ("cuda", "cpu")
    if raw_device in supported:
        return raw_device
    if "cpu" in supported:
        return "cpu"
    return supported[0]


def detect_runtime(*, find_spec: Callable[[str], object | None] = importlib.util.find_spec) -> dict[str, str]:
    return {
        "platform": platform.system().lower(),
        "device": detect_device("auto", find_spec=find_spec),
    }


def qwen_venv_python_paths(venv: Path) -> list[Path]:
    return [venv / "Scripts" / "python.exe", venv / "bin" / "python"]


def qwen_python_candidates(explicit: str | None = None, *, include_current: bool = True) -> list[str]:
    candidates: list[str] = []
    if explicit:
        candidates.append(explicit)
    for env_name in ("RIMAGINATION_QWEN_PYTHON", "BILI_NOTE_QWEN_PYTHON", "DOUYIN_NOTE_QWEN_PYTHON"):
        value = os.environ.get(env_name)
        if value:
            candidates.append(value)
    cache_dir = shared_cache_dir()
    for venv in (
        cache_dir / "qwen3-asr-venv",
        Path.home() / ".cache" / "dy-note" / "qwen3-asr-venv",
        Path.home() / ".cache" / "douyin-note" / "qwen3-asr-venv",
    ):
        candidates.extend(str(path) for path in qwen_venv_python_paths(venv))
    if include_current:
        candidates.append(sys.executable)
    return candidates


def find_qwen_python(explicit: str | None = None) -> str:
    for candidate in qwen_python_candidates(explicit):
        if candidate and Path(candidate).exists():
            return candidate
    return explicit or sys.executable


def qwen_available(*, find_spec: Callable[[str], object | None] = importlib.util.find_spec) -> bool:
    try:
        if find_spec("qwen_asr") is not None:
            return True
    except Exception:
        pass
    return any(Path(candidate).exists() for candidate in qwen_python_candidates(None, include_current=False))


def mlx_whisper_cli_candidates(
    explicit: str | None = None,
    *,
    which: Callable[[str], str | None] = shutil.which,
    include_local_fallback: bool = True,
) -> list[str]:
    candidates: list[str] = []
    if explicit:
        candidates.append(explicit)
    if include_local_fallback:
        for env_name in ("RIMAGINATION_MLX_WHISPER_CLI", "BILI_NOTE_MLX_WHISPER_CLI"):
            value = os.environ.get(env_name)
            if value:
                candidates.append(value)
    which_hit = which("mlx_whisper")
    if which_hit:
        candidates.append(which_hit)
    if include_local_fallback:
        candidates.append(str(Path.home() / ".local" / "bin" / "mlx_whisper"))
    return candidates


def find_mlx_whisper_cli(
    explicit: str | None = None,
    *,
    which: Callable[[str], str | None] = shutil.which,
    include_local_fallback: bool = True,
) -> str | None:
    def _resolve_candidate(candidate: str) -> str | None:
        if not candidate:
            return None
        expanded = Path(candidate).expanduser()
        if expanded.is_file():
            return str(expanded)
        return which(candidate)

    if explicit:
        hit = _resolve_candidate(explicit)
        if hit:
            return hit
    if include_local_fallback:
        for env_name in ("RIMAGINATION_MLX_WHISPER_CLI", "BILI_NOTE_MLX_WHISPER_CLI"):
            value = os.environ.get(env_name)
            if value:
                hit = _resolve_candidate(value)
                if hit:
                    return hit
    which_hit = which("mlx_whisper")
    if which_hit:
        return which_hit
    if include_local_fallback:
        local_bin = Path.home() / ".local" / "bin" / "mlx_whisper"
        if local_bin.is_file():
            return str(local_bin)
    return None


def probe_mlx_whisper(
    which: Callable[[str], str | None] = shutil.which,
    find_spec: Callable[[str], object | None] = importlib.util.find_spec,
    explicit_cli: str | None = None,
) -> dict[str, Any]:
    try:
        has_module = find_spec("mlx_whisper") is not None
    except Exception as exc:
        return {
            "ok": False,
            "source": None,
            "path": None,
            "supported_devices": list(BACKEND_SPECS["mlx-whisper"]["devices"]),
            "error": type(exc).__name__,
            "message": str(exc),
        }

    if has_module and explicit_cli is None:
        return {
            "ok": True,
            "source": "python-module",
            "path": None,
            "supported_devices": list(BACKEND_SPECS["mlx-whisper"]["devices"]),
        }

    use_local_fallback = which is shutil.which or explicit_cli is not None
    cli_path = find_mlx_whisper_cli(
        explicit_cli,
        which=which,
        include_local_fallback=use_local_fallback,
    )
    if cli_path:
        return {
            "ok": True,
            "source": "cli",
            "path": cli_path,
            "supported_devices": list(BACKEND_SPECS["mlx-whisper"]["devices"]),
        }

    return {
        "ok": False,
        "source": None,
        "path": None,
        "supported_devices": list(BACKEND_SPECS["mlx-whisper"]["devices"]),
        "hint": (
            "On macOS (darwin + mps), install mlx-whisper with "
            "`uv tool install mlx-whisper` or `python -m pip install mlx-whisper`."
        ),
    }


def mlx_whisper_available(
    explicit_cli: str | None = None,
    *,
    which: Callable[[str], str | None] = shutil.which,
    find_spec: Callable[[str], object | None] = importlib.util.find_spec,
) -> bool:
    return bool(probe_mlx_whisper(which=which, find_spec=find_spec, explicit_cli=explicit_cli)["ok"])


def resolve_asr_backend(
    requested: str,
    language: str = "zh",
    *,
    runtime: dict[str, str] | None = None,
    find_spec: Callable[[str], object | None] = importlib.util.find_spec,
    qwen_check: Callable[[], bool] | None = None,
    mlx_check: Callable[[], bool] | None = None,
) -> str:
    key = ASR_BACKEND_ALIASES.get((requested or "auto").lower())
    if not key:
        raise ValueError(f"Unsupported ASR backend: {requested}")
    if key != "auto":
        return key

    is_qwen_ok = qwen_check if qwen_check is not None else (lambda: qwen_available(find_spec=find_spec))
    is_mlx_ok = mlx_check if mlx_check is not None else (lambda: mlx_whisper_available(find_spec=find_spec))

    if is_chinese_language(language) and is_qwen_ok():
        return "qwen3-asr"

    rt = runtime if runtime is not None else detect_runtime(find_spec=find_spec)
    priority = ASR_AUTO_PRIORITY.get((rt["platform"], rt["device"]), DEFAULT_ASR_AUTO_PRIORITY)
    for backend in priority:
        if backend == "mlx-whisper":
            if is_mlx_ok():
                return backend
            continue
        module_name = BACKEND_SPECS[backend]["module"]
        if find_spec(module_name) is not None:
            return backend

    if is_qwen_ok():
        return "qwen3-asr"
    return "openai-whisper"


def resolve_mlx_whisper_model(model_name: str, aliases: dict[str, str] | None = None) -> str:
    cleaned = (model_name or "").strip()
    if "/" in cleaned or Path(cleaned).expanduser().exists():
        return cleaned
    alias_map = aliases if aliases is not None else load_asr_config()["mlx_whisper_model_aliases"]
    return alias_map.get(cleaned.lower(), cleaned)


def asr_default_model(
    backend: str,
    asr_model: str | None,
    whisper_model: str | None,
    *,
    config_path: str | Path | None = None,
) -> str:
    config = load_asr_config(config_path)
    model_name = ""
    spec = BACKEND_SPECS.get(backend)
    if asr_model and asr_model.strip():
        model_name = asr_model.strip()
    elif whisper_model and whisper_model.strip() and spec and spec["whisper_family"]:
        model_name = whisper_model.strip()
    else:
        for env_name in (spec["model_env_vars"] if spec else ()):
            value = (os.environ.get(env_name) or "").strip()
            if value:
                model_name = value
                break
        if not model_name:
            model_name = config["default_models"].get(backend) or DEFAULT_ASR_MODELS.get(backend, "base")
    if backend == "mlx-whisper":
        return resolve_mlx_whisper_model(model_name, config["mlx_whisper_model_aliases"])
    return model_name
