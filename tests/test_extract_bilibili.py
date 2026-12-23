import importlib.util
import json
import subprocess
import sys
import types
from pathlib import Path
import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "extract_bilibili.py"


def load_module():
    spec = importlib.util.spec_from_file_location("extract_bilibili", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_help_exposes_asr_backend_options():
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--help"],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "--asr-backend" in result.stdout
    assert "--asr-model" in result.stdout
    assert "--asr-config" in result.stdout
    assert "--asr-device" in result.stdout
    assert "--asr-compute-type" in result.stdout
    assert "--qwen-python" in result.stdout
    assert "--mlx-whisper-cli" in result.stdout
    assert "--download-subtitles" in result.stdout
    assert "mlx-whisper" in result.stdout


def test_resolve_asr_backend_auto_prefers_faster_whisper(monkeypatch):
    module = load_module()

    available = {"faster_whisper": True, "funasr": True, "whisper": True}

    def fake_find_spec(name):
        return object() if available.get(name) else None

    monkeypatch.setattr(module.importlib.util, "find_spec", fake_find_spec)
    monkeypatch.setattr(module, "qwen_available", lambda: False)
    monkeypatch.setattr(module, "mlx_whisper_available", lambda: False)

    assert module.resolve_asr_backend("auto", "en") == "faster-whisper"
    assert module.resolve_asr_backend("funasr") == "funasr"


def test_resolve_asr_backend_auto_prefers_qwen_for_chinese(monkeypatch):
    module = load_module()

    monkeypatch.setattr(module, "qwen_available", lambda: True)

    assert module.resolve_asr_backend("auto", "zh") == "qwen3-asr"
    assert module.resolve_asr_backend("auto", "Chinese") == "qwen3-asr"


def test_resolve_asr_backend_mlx_aliases_and_platform_routing(monkeypatch):
    module = load_module()

    assert module.resolve_asr_backend("mlx") == "mlx-whisper"
    assert module.resolve_asr_backend("mlx-whisper") == "mlx-whisper"
    assert module.resolve_asr_backend("mlx_whisper") == "mlx-whisper"

    monkeypatch.setattr(module, "mlx_whisper_available", lambda: True)
    monkeypatch.setattr(module, "qwen_available", lambda: False)
    monkeypatch.setattr(module, "detect_runtime", lambda: {"platform": "darwin", "device": "mps"})
    monkeypatch.setattr(module.importlib.util, "find_spec", lambda name: object() if name == "faster_whisper" else None)

    assert module.resolve_asr_backend("auto", "en") == "mlx-whisper"
    assert module.resolve_asr_backend("auto", "zh") == "mlx-whisper"

    monkeypatch.setattr(module, "qwen_available", lambda: True)
    assert module.resolve_asr_backend("auto", "zh") == "qwen3-asr"
    assert module.resolve_asr_backend("auto", "en") == "mlx-whisper"

    monkeypatch.setattr(module, "qwen_available", lambda: False)
    monkeypatch.setattr(module, "detect_runtime", lambda: {"platform": "linux", "device": "cuda"})
    assert module.resolve_asr_backend("auto", "en") == "faster-whisper"

    monkeypatch.setattr(module, "detect_runtime", lambda: {"platform": "windows", "device": "cpu"})
    assert module.resolve_asr_backend("auto", "en") == "faster-whisper"


def test_detect_device_matches_backend_supported_devices(monkeypatch):
    module = load_module()

    monkeypatch.setattr(module, "detect_runtime", lambda: {"platform": "darwin", "device": "mps"})
    assert module.detect_device("auto") == "mps"
    assert module.detect_device("auto", backend="mlx-whisper") == "mps"
    assert module.detect_device("auto", backend="faster-whisper") == "cpu"
    assert module.detect_device("auto", backend="funasr") == "cpu"
    assert module.detect_device("auto", backend="qwen3-asr") == "cpu"

    monkeypatch.setattr(module, "detect_runtime", lambda: {"platform": "linux", "device": "cuda"})
    assert module.detect_device("auto") == "cuda"
    assert module.detect_device("auto", backend="faster-whisper") == "cuda"
    assert module.detect_device("auto", backend="funasr") == "cuda"
    assert module.detect_device("auto", backend="mlx-whisper") == "mps"

    monkeypatch.setattr(module, "detect_runtime", lambda: {"platform": "windows", "device": "cpu"})
    assert module.detect_device("auto") == "cpu"
    assert module.detect_device("auto", backend="faster-whisper") == "cpu"
    assert module.detect_device("cpu", backend="faster-whisper") == "cpu"


def test_asr_default_model_config_and_overrides(tmp_path, monkeypatch):
    module = load_module()

    for env_name in (
        "RIMAGINATION_ASR_CONFIG",
        "BILI_NOTE_ASR_CONFIG",
        "RIMAGINATION_QWEN_MODEL",
        "BILI_NOTE_QWEN_MODEL",
        "RIMAGINATION_FASTER_WHISPER_MODEL",
        "BILI_NOTE_FASTER_WHISPER_MODEL",
        "RIMAGINATION_OPENAI_WHISPER_MODEL",
        "BILI_NOTE_OPENAI_WHISPER_MODEL",
        "BILI_NOTE_WHISPER_MODEL",
        "RIMAGINATION_FUNASR_MODEL",
        "BILI_NOTE_FUNASR_MODEL",
        "RIMAGINATION_MLX_WHISPER_MODEL",
        "BILI_NOTE_MLX_WHISPER_MODEL",
    ):
        monkeypatch.delenv(env_name, raising=False)
    monkeypatch.setenv("RIMAGINATION_NOTE_CACHE", str(tmp_path / "cache"))

    assert module.asr_default_model("mlx-whisper", None, None) == "mlx-community/whisper-large-v3-turbo"
    assert module.asr_default_model("qwen3-asr", None, None) == "Qwen/Qwen3-ASR-0.6B"
    assert module.asr_default_model("faster-whisper", None, None) == "base"
    assert module.asr_default_model("openai-whisper", None, None) == "base"
    assert module.asr_default_model("funasr", None, None) == "iic/SenseVoiceSmall"

    assert module.asr_default_model("mlx-whisper", "turbo", None) == "mlx-community/whisper-large-v3-turbo"
    assert module.asr_default_model("mlx-whisper", "base", None) == "mlx-community/whisper-base-mlx"
    assert module.asr_default_model("mlx-whisper", "small", None) == "mlx-community/whisper-small-mlx"
    assert module.asr_default_model("mlx-whisper", "large-v3", None) == "mlx-community/whisper-large-v3-mlx"
    assert module.asr_default_model("mlx-whisper", "org/custom-whisper", None) == "org/custom-whisper"

    shared_dir = tmp_path / "cache"
    shared_dir.mkdir(parents=True)
    (shared_dir / "asr_config.json").write_text(
        json.dumps({"default_models": {"mlx-whisper": "medium"}}),
        encoding="utf-8",
    )
    assert module.asr_default_model("mlx-whisper", None, None) == "mlx-community/whisper-medium-mlx"

    monkeypatch.setenv("RIMAGINATION_MLX_WHISPER_MODEL", "small")
    assert module.asr_default_model("mlx-whisper", None, None) == "mlx-community/whisper-small-mlx"
    monkeypatch.delenv("RIMAGINATION_MLX_WHISPER_MODEL")

    env_cfg = tmp_path / "env_asr.json"
    env_cfg.write_text(
        json.dumps({"default_models": {"mlx-whisper": "tiny"}}),
        encoding="utf-8",
    )
    monkeypatch.setenv("RIMAGINATION_ASR_CONFIG", str(env_cfg))
    assert module.asr_default_model("mlx-whisper", None, None) == "mlx-community/whisper-tiny"

    explicit_cfg = tmp_path / "explicit_asr.json"
    explicit_cfg.write_text(
        json.dumps(
            {
                "default_models": {"mlx-whisper": "fast-local"},
                "mlx_whisper_model_aliases": {"fast-local": "org/fast-mlx"},
            }
        ),
        encoding="utf-8",
    )
    assert module.asr_default_model("mlx-whisper", None, None, config_path=explicit_cfg) == "org/fast-mlx"

    with pytest.raises(FileNotFoundError):
        module.asr_default_model("mlx-whisper", None, None, config_path=tmp_path / "missing.json")

    bad_cfg = tmp_path / "bad.json"
    bad_cfg.write_text("{not-json", encoding="utf-8")
    with pytest.raises(ValueError):
        module.asr_default_model("mlx-whisper", None, None, config_path=bad_cfg)


def test_mlx_whisper_language_normalization():
    module = load_module()

    assert module.mlx_whisper_language("zh-CN") == "zh"
    assert module.mlx_whisper_language("zh_CN") == "zh"
    assert module.mlx_whisper_language("Chinese") == "zh"
    assert module.mlx_whisper_language("mandarin") == "zh"
    assert module.mlx_whisper_language("en-US") == "en"
    assert module.mlx_whisper_language("English") == "en"
    assert module.mlx_whisper_language("it-IT") == "it"
    assert module.mlx_whisper_language("Italian") == "it"
    assert module.mlx_whisper_language("ja-JP") == "ja"
    assert module.mlx_whisper_language("fr-FR") == "fr"
    assert module.mlx_whisper_language("French") == "fr"
    assert module.mlx_whisper_language("ko-KR") == "ko"
    assert module.mlx_whisper_language("auto") is None
    assert module.mlx_whisper_language("") is None
    assert module.mlx_whisper_language(None) is None
    assert module.mlx_whisper_language("none") is None


def test_transcribe_wavs_mlx_whisper_python_module(tmp_path, monkeypatch):
    module = load_module()
    calls = []

    fake_mlx = types.ModuleType("mlx_whisper")

    def fake_transcribe(wav, **kwargs):
        calls.append((wav, kwargs))
        return {
            "language": "zh",
            "text": "你好世界",
            "segments": [
                {
                    "id": 0,
                    "start": 0.0,
                    "end": 1.5,
                    "text": "你好",
                    "avg_logprob": -0.1,
                    "no_speech_prob": 0.01,
                },
                {
                    "id": 1,
                    "start": 1.5,
                    "end": 3.0,
                    "text": "世界",
                    "avg_logprob": -0.2,
                    "no_speech_prob": 0.02,
                },
            ],
        }

    fake_mlx.transcribe = fake_transcribe
    monkeypatch.setitem(sys.modules, "mlx_whisper", fake_mlx)
    monkeypatch.setattr(module.importlib.util, "find_spec", lambda name: object() if name == "mlx_whisper" else None)

    wav = tmp_path / "p01_123.wav"
    wav.write_bytes(b"RIFF")
    manifest = [{"page": 1, "cid": "123", "part": "Intro", "duration": 3, "wav": str(wav)}]

    results = module.transcribe_wavs_mlx_whisper(manifest, tmp_path, "turbo", "zh-CN")
    assert len(calls) == 1
    assert calls[0][0] == str(wav)
    assert calls[0][1] == {
        "path_or_hf_repo": "mlx-community/whisper-large-v3-turbo",
        "language": "zh",
        "task": "transcribe",
        "verbose": False,
    }
    txt_path = Path(results[0]["transcript_txt"])
    json_path = Path(results[0]["transcript_json"])
    assert txt_path.read_text(encoding="utf-8") == "你好世界"
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["backend"] == "mlx-whisper"
    assert payload["model"] == "mlx-community/whisper-large-v3-turbo"
    assert payload["device"] == "mps"
    assert payload["runner"] == "python"
    assert payload["language"] == "zh"
    assert payload["text"] == "你好世界"
    assert len(payload["segments"]) == 2

    module.transcribe_wavs_mlx_whisper(manifest, tmp_path, "turbo", "zh-CN", force=False)
    assert len(calls) == 1

    module.transcribe_wavs_mlx_whisper(manifest, tmp_path, "turbo", "zh-CN", force=True)
    assert len(calls) == 2


def test_transcribe_wavs_mlx_whisper_cli_and_missing_output(tmp_path, monkeypatch):
    module = load_module()
    captured = []

    monkeypatch.setattr(module.importlib.util, "find_spec", lambda name: None)
    monkeypatch.setattr(module, "find_mlx_whisper_cli", lambda explicit=None: explicit or "/fake/bin/mlx_whisper")

    def fake_run_ok(cmd, **kwargs):
        captured.append(cmd)
        out_dir = Path(cmd[cmd.index("--output-dir") + 1])
        out_name = cmd[cmd.index("--output-name") + 1]
        (out_dir / f"{out_name}.json").write_text(
            json.dumps(
                {
                    "language": "en",
                    "text": "",
                    "segments": [
                        {
                            "id": 0,
                            "start": 0.0,
                            "end": 2.0,
                            "text": "Hello world",
                            "avg_logprob": -0.15,
                            "no_speech_prob": 0.0,
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(module.subprocess, "run", fake_run_ok)
    wav = tmp_path / "p01_456.wav"
    wav.write_bytes(b"RIFF")
    manifest = [{"page": 1, "cid": "456", "part": "Demo", "duration": 2, "wav": str(wav)}]

    results = module.transcribe_wavs_mlx_whisper(manifest, tmp_path, "small", "en-US")
    cmd = captured[0]
    assert cmd[0] == "/fake/bin/mlx_whisper"
    assert cmd[cmd.index("--model") + 1] == "mlx-community/whisper-small-mlx"
    assert cmd[cmd.index("--output-format") + 1] == "json"
    assert cmd[cmd.index("--task") + 1] == "transcribe"
    assert cmd[cmd.index("--verbose") + 1] == "False"
    assert cmd[cmd.index("--language") + 1] == "en"
    assert Path(results[0]["transcript_txt"]).read_text(encoding="utf-8") == "Hello world"
    payload = json.loads(Path(results[0]["transcript_json"]).read_text(encoding="utf-8"))
    assert payload["runner"] == "cli"
    assert payload["backend"] == "mlx-whisper"
    assert payload["text"] == "Hello world"

    def fake_run_silent_skip(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 0, stdout="Skipping audio due to RuntimeError", stderr="")

    monkeypatch.setattr(module.subprocess, "run", fake_run_silent_skip)
    with pytest.raises(RuntimeError, match="did not produce"):
        module.transcribe_wavs_mlx_whisper(manifest, tmp_path, "small", "en-US", force=True)


def test_mlx_whisper_output_archives_into_evidence_index(tmp_path, monkeypatch):
    module = load_module()
    archive_spec = importlib.util.spec_from_file_location(
        "archive_bili_materials", ROOT / "scripts" / "archive_bili_materials.py"
    )
    archive_module = importlib.util.module_from_spec(archive_spec)
    assert archive_spec.loader is not None
    archive_spec.loader.exec_module(archive_module)

    fake_mlx = types.ModuleType("mlx_whisper")
    fake_mlx.transcribe = lambda wav, **kwargs: {
        "language": "zh",
        "text": "测试转写归档",
        "segments": [{"id": 0, "start": 0.0, "end": 3.0, "text": "测试转写归档"}],
    }
    monkeypatch.setitem(sys.modules, "mlx_whisper", fake_mlx)
    monkeypatch.setattr(module.importlib.util, "find_spec", lambda name: object() if name == "mlx_whisper" else None)

    extract_dir = tmp_path / "extract"
    archive_dir = tmp_path / "archive"
    extract_dir.mkdir()
    wav = extract_dir / "p01_123.wav"
    wav.write_bytes(b"RIFF")
    manifest = [{"page": 1, "cid": "123", "part": "Intro", "duration": 3, "wav": str(wav)}]
    transcripts = module.transcribe_wavs_mlx_whisper(manifest, extract_dir, "turbo", "zh")
    (extract_dir / "run_summary.json").write_text(
        json.dumps({"bvid": "BV1test", "aid": 1, "transcripts": transcripts}, ensure_ascii=False),
        encoding="utf-8",
    )

    summary = archive_module.archive_subtitles(extract_dir, archive_dir)
    assert summary["available"] is True
    evidence_path = archive_dir / "indexes" / "字幕证据索引.jsonl"
    assert evidence_path.is_file()
    evidence_text = evidence_path.read_text(encoding="utf-8")
    assert "测试转写归档" in evidence_text
    assert "P01@00:00:00-00:00:03" in evidence_text


def test_write_bilibili_subtitle_outputs(tmp_path):
    module = load_module()
    payload = {
        "body": [
            {"from": 0.0, "to": 1.2, "content": "第一句"},
            {"from": 1.2, "to": 3.4, "content": "第二句"},
        ]
    }

    outputs = module.write_bilibili_subtitle_outputs(payload, tmp_path, "p01_123", "zh-CN")

    assert Path(outputs["json"]).exists()
    assert Path(outputs["txt"]).read_text(encoding="utf-8") == "第一句\n第二句\n"
    srt = Path(outputs["srt"]).read_text(encoding="utf-8")
    assert "00:00:00,000 --> 00:00:01,200" in srt
    assert "00:00:01,200 --> 00:00:03,400" in srt
