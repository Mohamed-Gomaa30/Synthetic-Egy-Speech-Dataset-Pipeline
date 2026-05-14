from typing import Optional
from pydantic import BaseModel, Field, field_validator, model_validator, SecretStr, ConfigDict


class SourceDatasetConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')

    dataset_id: str = Field(default="MohamedGomaa30/Egyptian-Speech-Audio-Text-1k", pattern=r'^[a-zA-Z0-9_-]+/[a-zA-Z0-9._-]+$')
    split: str = Field(default="train", min_length=1)
    sample_limit: Optional[int] = Field(default=None, gt=0)
    text_column: str = Field(default="text", min_length=1)
    audio_column: str = Field(default="audio", min_length=1)
    cache_dir: Optional[str] = Field(default="data/cache", min_length=1)


class TTSModelConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')

    name: str = Field(min_length=1)
    model_id: str = Field(pattern=r'^[a-zA-Z0-9_-]+/[a-zA-Z0-9._-]+$')
    sample_rate: int = Field(default=24000, gt=0)
    device: Optional[str] = Field(default=None, pattern=r'^(cuda|cpu)$')


class ASRConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')

    model_id: str = Field(default="NAMAA-Space/EgypTalk-ASR-v2", pattern=r'^[a-zA-Z0-9_-]+/[a-zA-Z0-9._-]+$')
    batch_size: int = Field(default=6, ge=1, le=16)
    device: Optional[str] = Field(default=None, pattern=r'^(cuda|cpu)$')
    mixed_precision: bool = Field(default=False)


class QualityThresholdConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')

    max_absolute_wer: float = Field(default=0.30, ge=0.0, le=1.0)
    max_wer_degradation: float = Field(default=0.15, ge=0.0, le=1.0)
    min_duration_sec: float = Field(default=1.0, gt=0.0)
    max_duration_sec: float = Field(default=30.0)
    max_silence_ratio: float = Field(default=0.3, ge=0.0, le=1.0)

    @model_validator(mode='after')
    def _check_duration_bounds(self) -> "QualityThresholdConfig":
        if self.min_duration_sec >= self.max_duration_sec:
            raise ValueError(
                f"min_duration_sec ({self.min_duration_sec}) must be less than max_duration_sec ({self.max_duration_sec})"
            )
        return self


class SynthesisConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')

    workers: int = Field(default=2, ge=1, le=8)
    batch_size: int = Field(default=1, ge=1)
    retries: int = Field(default=3, ge=1, le=10)
    caching: bool = Field(default=True)


class AcceptanceRulesConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')

    auto_accept: bool = Field(default=True)
    require_duration_check: bool = Field(default=True)
    require_silence_check: bool = Field(default=True)
    require_wer_check: bool = Field(default=True)
    require_degradation_check: bool = Field(default=True)


class MOSConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')

    model_id: str = Field(default="sarulab-speech/UTMOSv2", pattern=r'^[a-zA-Z0-9_-]+/[a-zA-Z0-9._-]+$')
    device: Optional[str] = Field(default=None, pattern=r'^(cuda|cpu)$')
    fallback_to_heuristic: bool = Field(default=True)


class GPUConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')

    device: str = Field(default="cuda", pattern=r'^(cuda|cpu)$')
    max_memory_gb: int = Field(default=14, ge=8, le=64)
    auto_batch_size: bool = Field(default=True)
    fallback_to_cpu: bool = Field(default=True)


_DEFAULT_TTS_MODELS = [
    {"name": "chatterbox_egyptian", "model_id": "oddadmix/chatterbox-egyptian-v0", "sample_rate": 24000},
    {"name": "lahgtna", "model_id": "oddadmix/lahgtna-omnivoice-v2", "sample_rate": 24000},
    {"name": "habibi", "model_id": "SWivid/Habibi-TTS", "sample_rate": 24000},
    {"name": "egtts_v01", "model_id": "OmarSamir/EGTTS-V0.1", "sample_rate": 24000},
]


class ExportConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')

    output_dir: str = Field(default="output", min_length=1)
    sample_size: int = Field(default=50, ge=1)
    include_training_manifest: bool = Field(default=True)


class OrchestrationConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')

    log_dir: str = Field(default="logs", min_length=1)
    report_path: str = Field(default="data/pipeline_report.json", min_length=1, pattern=r'\.json$')
    progress_interval: int = Field(default=100, ge=1)
    force_rerun: bool = Field(default=False)


class PipelineConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')

    source: SourceDatasetConfig = Field(default_factory=SourceDatasetConfig)
    tts_models: list[TTSModelConfig] = Field(default_factory=lambda: [TTSModelConfig(**m) for m in _DEFAULT_TTS_MODELS], min_length=1, max_length=4)
    asr: ASRConfig = Field(default_factory=ASRConfig)
    quality: QualityThresholdConfig = Field(default_factory=QualityThresholdConfig)
    synthesis: SynthesisConfig = Field(default_factory=SynthesisConfig)
    acceptance: AcceptanceRulesConfig = Field(default_factory=AcceptanceRulesConfig)
    gpu: GPUConfig = Field(default_factory=GPUConfig)
    mos: MOSConfig = Field(default_factory=MOSConfig)
    export: ExportConfig = Field(default_factory=ExportConfig)
    orchestration: OrchestrationConfig = Field(default_factory=OrchestrationConfig)
    hf_token: Optional[SecretStr] = Field(default=None)

    @model_validator(mode='after')
    def _check_cross_field(self) -> "PipelineConfig":
        names = [m.name for m in self.tts_models]
        seen = set()
        for name in names:
            if name in seen:
                raise ValueError(f"TTS model names must be unique; duplicate found: {name}")
            seen.add(name)
        if self.quality.max_absolute_wer < self.quality.max_wer_degradation:
            raise ValueError(
                f"max_absolute_wer ({self.quality.max_absolute_wer}) should be >= max_wer_degradation ({self.quality.max_wer_degradation}) to avoid rejecting all samples"
            )
        return self
