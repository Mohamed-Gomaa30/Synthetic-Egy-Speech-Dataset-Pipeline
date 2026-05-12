from src.config.schema import PipelineConfig, TTSModelConfig


def test_default_source_dataset_id():
    config = PipelineConfig()
    assert config.source.dataset_id == "MohamedGomaa30/Egyptian-Speech-Audio-Text-1k"


def test_default_asr_model_id():
    config = PipelineConfig()
    assert config.asr.model_id == "NAMAA-Space/EgypTalk-ASR-v2"


def test_default_tts_model_ids_egyptian():
    config = PipelineConfig()
    expected_ids = [
        "oddadmix/chatterbox-egyptian-v0",
        "oddadmix/lahgtna-omnivoice-v2",
        "SWivid/Habibi-TTS",
        "OmarSamir/EGTTS-V0.1",
    ]
    actual_ids = [m.model_id for m in config.tts_models]
    assert actual_ids == expected_ids


def test_dialect_swap_config_only():
    config = PipelineConfig(
        source={"dataset_id": "some-org/levantine-dataset"},
        tts_models=[
            {"name": "model_a", "model_id": "org/tts-a", "sample_rate": 24000},
            {"name": "model_b", "model_id": "org/tts-b", "sample_rate": 24000},
            {"name": "model_c", "model_id": "org/tts-c", "sample_rate": 24000},
            {"name": "model_d", "model_id": "org/tts-d", "sample_rate": 24000},
        ],
        asr={"model_id": "org/levantine-asr"},
    )
    assert config.source.dataset_id == "some-org/levantine-dataset"
    assert config.asr.model_id == "org/levantine-asr"
    assert len(config.tts_models) == 4
