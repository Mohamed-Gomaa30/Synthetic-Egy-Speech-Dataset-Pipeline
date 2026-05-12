from src.config.schema import (
    PipelineConfig,
    SourceDatasetConfig,
    GPUConfig,
    QualityThresholdConfig,
    SynthesisConfig,
    AcceptanceRulesConfig,
    TTSModelConfig,
    ASRConfig,
)


def test_pipeline_config_defaults():
    config = PipelineConfig()
    assert isinstance(config.source, SourceDatasetConfig)
    assert isinstance(config.asr, ASRConfig)
    assert isinstance(config.quality, QualityThresholdConfig)
    assert isinstance(config.synthesis, SynthesisConfig)
    assert isinstance(config.acceptance, AcceptanceRulesConfig)
    assert isinstance(config.gpu, GPUConfig)
    assert len(config.tts_models) == 4


def test_source_dataset_config_default():
    config = SourceDatasetConfig()
    assert config.dataset_id == "MohamedGomaa30/Egyptian-Speech-Audio-Text-1k"


def test_gpu_config_default():
    config = GPUConfig()
    assert config.device == "cuda"


def test_quality_threshold_max_absolute_wer_default():
    config = QualityThresholdConfig()
    assert config.max_absolute_wer == 0.30


def test_quality_threshold_max_wer_degradation_default():
    config = QualityThresholdConfig()
    assert config.max_wer_degradation == 0.15


def test_synthesis_workers_default():
    config = SynthesisConfig()
    assert config.workers == 2


def test_synthesis_retries_default():
    config = SynthesisConfig()
    assert config.retries == 3


def test_acceptance_rules_auto_accept_default():
    config = AcceptanceRulesConfig()
    assert config.auto_accept is True


def test_default_tts_model_names():
    config = PipelineConfig()
    names = [m.name for m in config.tts_models]
    assert names == ["chatterbox_egyptian", "lahgtna", "habibi", "egtts_v01"]
