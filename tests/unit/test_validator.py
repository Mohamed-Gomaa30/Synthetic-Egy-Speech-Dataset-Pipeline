import pytest

from src.config.validator import validate_config


def _valid_config_dict():
    return {
        "source": {"dataset_id": "org/data", "split": "train", "text_column": "text", "audio_column": "audio"},
        "tts_models": [
            {"name": "chatterbox_egyptian", "model_id": "oddadmix/chatterbox-egyptian-v0", "sample_rate": 24000},
            {"name": "lahgtna", "model_id": "oddadmix/lahgtna-omnivoice-v2", "sample_rate": 24000},
            {"name": "habibi", "model_id": "SWivid/Habibi-TTS", "sample_rate": 24000},
            {"name": "egtts_v01", "model_id": "OmarSamir/EGTTS-V0.1", "sample_rate": 24000},
        ],
        "asr": {"model_id": "NAMAA-Space/EgypTalk-ASR-v2", "batch_size": 6, "mixed_precision": False},
        "quality": {"max_absolute_wer": 0.30, "max_wer_degradation": 0.15, "min_duration_sec": 1.0, "max_duration_sec": 30.0, "max_silence_ratio": 0.3},
        "synthesis": {"workers": 2, "batch_size": 1, "retries": 3, "caching": True, "max_tokens": 500},
        "acceptance": {"auto_accept": True, "require_duration_check": True, "require_silence_check": True, "require_wer_check": True, "require_degradation_check": True},
        "gpu": {"device": "cuda", "max_memory_gb": 14, "auto_batch_size": True, "fallback_to_cpu": True},
    }


def test_valid_config_no_errors():
    errors, warnings = validate_config(_valid_config_dict(), check_gpu=False)
    assert len(errors) == 0
    assert len(warnings) == 0


def test_max_absolute_wer_out_of_range():
    d = _valid_config_dict()
    d["quality"]["max_absolute_wer"] = 1.5
    errors, warnings = validate_config(d, check_gpu=False)
    field_paths = [e["field"] for e in errors]
    assert any("max_absolute_wer" in fp for fp in field_paths)


def test_min_duration_gte_max_duration():
    d = _valid_config_dict()
    d["quality"]["min_duration_sec"] = 10.0
    d["quality"]["max_duration_sec"] = 5.0
    errors, warnings = validate_config(d, check_gpu=False)
    messages = [e["message"] for e in errors]
    assert any("min_duration_sec" in m for m in messages)


def test_gpu_memory_below_minimum():
    d = _valid_config_dict()
    d["gpu"]["max_memory_gb"] = 5
    errors, warnings = validate_config(d, check_gpu=False)
    messages = [e["message"] for e in errors]
    assert any("below minimum" in m for m in messages)


def test_gpu_memory_oom_warning():
    d = _valid_config_dict()
    d["gpu"]["max_memory_gb"] = 10
    d["synthesis"]["workers"] = 3
    errors, warnings = validate_config(d, check_gpu=False)
    messages = [w["message"] for w in warnings]
    assert any("OOM" in m for m in messages)


def test_tts_models_wrong_count():
    d = _valid_config_dict()
    d["tts_models"] = d["tts_models"][:3]
    errors, warnings = validate_config(d, check_gpu=False)
    messages = [e["message"] for e in errors]
    assert any("Exactly 4" in m for m in messages)


def test_duplicate_tts_names():
    d = _valid_config_dict()
    d["tts_models"][1]["name"] = "chatterbox_egyptian"
    errors, warnings = validate_config(d, check_gpu=False)
    messages = [e["message"] for e in errors]
    assert any("duplicate" in m.lower() for m in messages)


def test_unknown_field_with_suggestion():
    d = _valid_config_dict()
    d["quailty"] = d.pop("quality")
    errors, warnings = validate_config(d, check_gpu=False)
    messages = [e["message"] for e in errors]
    assert any("quality" in m for m in messages)


def test_multiple_errors_all_reported():
    d = _valid_config_dict()
    d["quality"]["max_absolute_wer"] = 1.5
    d["gpu"]["max_memory_gb"] = 5
    errors, warnings = validate_config(d, check_gpu=False)
    assert len(errors) >= 2


def test_cuda_unavailable_warning(monkeypatch):
    d = _valid_config_dict()
    d["gpu"]["fallback_to_cpu"] = True
    import torch
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    errors, warnings = validate_config(d, check_gpu=True)
    messages = [w["message"] for w in warnings]
    assert any("CUDA" in m for m in messages)
