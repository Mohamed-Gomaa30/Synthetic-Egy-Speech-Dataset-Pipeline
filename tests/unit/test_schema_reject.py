import pytest
from pydantic import ValidationError
from src.config.schema import (
    PipelineConfig,
    SourceDatasetConfig,
    QualityThresholdConfig,
    GPUConfig,
    TTSModelConfig,
    SynthesisConfig,
)


def _default_tts_list():
    return [
        {"name": "chatterbox_egyptian", "model_id": "oddadmix/chatterbox-egyptian-v0", "sample_rate": 24000},
        {"name": "lahgtna", "model_id": "oddadmix/lahgtna-omnivoice-v2", "sample_rate": 24000},
        {"name": "habibi", "model_id": "SWivid/Habibi-TTS", "sample_rate": 24000},
        {"name": "egtts_v01", "model_id": "OmarSamir/EGTTS-V0.1", "sample_rate": 24000},
    ]


def _make_pipeline_dict(**overrides):
    d = {
        "source": {"dataset_id": "org/data"},
        "tts_models": _default_tts_list(),
        "asr": {"model_id": "org/asr"},
        "quality": {"max_absolute_wer": 0.3, "max_wer_degradation": 0.15, "min_duration_sec": 1.0, "max_duration_sec": 30.0, "max_silence_ratio": 0.3},
        "synthesis": {"workers": 2, "batch_size": 1, "retries": 3, "caching": True, "max_tokens": 500},
        "acceptance": {"auto_accept": True, "require_duration_check": True, "require_silence_check": True, "require_wer_check": True, "require_degradation_check": True},
        "gpu": {"device": "cuda", "max_memory_gb": 14, "auto_batch_size": True, "fallback_to_cpu": True},
    }
    d.update(overrides)
    return d


def test_empty_dataset_id_rejected():
    with pytest.raises(ValidationError):
        SourceDatasetConfig(dataset_id="")


def test_dataset_id_no_slash_rejected():
    with pytest.raises(ValidationError):
        SourceDatasetConfig(dataset_id="no_slash")


def test_sample_limit_zero_rejected():
    with pytest.raises(ValidationError):
        SourceDatasetConfig(dataset_id="org/data", sample_limit=0)


def test_sample_limit_negative_rejected():
    with pytest.raises(ValidationError):
        SourceDatasetConfig(dataset_id="org/data", sample_limit=-5)


def test_sample_limit_valid_positive():
    config = SourceDatasetConfig(dataset_id="org/data", sample_limit=10)
    assert config.sample_limit == 10


def test_tts_models_too_few():
    d = _make_pipeline_dict()
    d["tts_models"] = _default_tts_list()[:3]
    with pytest.raises(ValidationError):
        PipelineConfig.model_validate(d)


def test_tts_models_too_many():
    d = _make_pipeline_dict()
    tts = _default_tts_list() + [{"name": "extra", "model_id": "org/extra", "sample_rate": 24000}]
    d["tts_models"] = tts
    with pytest.raises(ValidationError):
        PipelineConfig.model_validate(d)


def test_duplicate_tts_model_names():
    d = _make_pipeline_dict()
    d["tts_models"][1]["name"] = "chatterbox_egyptian"
    with pytest.raises(ValidationError, match="duplicate"):
        PipelineConfig.model_validate(d)


def test_max_absolute_wer_above_range():
    with pytest.raises(ValidationError):
        QualityThresholdConfig(max_absolute_wer=1.5)


def test_max_absolute_wer_below_range():
    with pytest.raises(ValidationError):
        QualityThresholdConfig(max_absolute_wer=-0.1)


def test_min_duration_sec_zero():
    with pytest.raises(ValidationError):
        QualityThresholdConfig(min_duration_sec=0)


def test_min_duration_gte_max_duration():
    with pytest.raises(ValidationError, match="min_duration_sec"):
        QualityThresholdConfig(min_duration_sec=10.0, max_duration_sec=5.0)


def test_extra_field_rejected():
    with pytest.raises(ValidationError):
        SourceDatasetConfig(dataset_id="org/data", unknown_field="value")


def test_gpu_device_invalid():
    with pytest.raises(ValidationError):
        GPUConfig(device="tpu")
