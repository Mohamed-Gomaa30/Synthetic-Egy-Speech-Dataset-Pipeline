# Data Model: Phase 0 — Configuration & Environment

**Feature**: 001-config-environment
**Date**: 2026-05-11
**Source**: [spec.md](./spec.md) | [research.md](./research.md)

## Entity Relationship

```
PipelineConfig (1)
├── SourceDatasetConfig (1)
├── TTSModelConfig (4)
├── ASRConfig (1)
├── QualityThresholdConfig (1)
├── SynthesisConfig (1)
├── AcceptanceRulesConfig (1)
└── GPUConfig (1)
```

## Entities

### PipelineConfig

Root configuration object. Single source of truth consumed by all pipeline phases.

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| source | SourceDatasetConfig | yes | — | Must be present |
| tts_models | list[TTSModelConfig] | yes | — | Must contain exactly 4 entries |
| asr | ASRConfig | yes | — | Must be present |
| quality | QualityThresholdConfig | yes | — | Must be present |
| synthesis | SynthesisConfig | yes | — | Must be present |
| acceptance | AcceptanceRulesConfig | yes | — | Must be present |
| gpu | GPUConfig | yes | — | Must be present |
| hf_token | SecretStr | no | env `HF_TOKEN` | Must be valid if set |

**Invariant**: No extra fields allowed (typos in configuration keys are rejected).

---

### SourceDatasetConfig

Identifies the Hugging Face dataset and how to load it.

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| dataset_id | str | yes | `MohamedGomaa30/Egyptian-Speech-Audio-Text-1k` | Must match `namespace/name` pattern, non-empty |
| split | str | yes | "train" | Must be non-empty |
| sample_limit | int | no | null (all) | If set, must be > 0 |
| text_column | str | yes | "text" | Must be non-empty |
| audio_column | str | yes | "audio" | Must be non-empty |

---

### TTSModelConfig

One TTS model definition in the four-model ensemble.

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| name | str | yes | — | Non-empty, unique across all 4 models |
| model_id | str | yes | — | Must match `namespace/name` pattern, non-empty |
| sample_rate | int | yes | 24000 | Must be > 0, must be one of [16000, 22050, 24000, 44100, 48000] |
| device | str | no | inherited from gpu.device | Must be "cuda" or "cpu" |

**Default Model Entries** (4 required):

| Name | model_id | sample_rate |
|------|----------|-------------|
| chatterbox_egyptian | `oddadmix/chatterbox-egyptian-v0` | 24000 |
| lahgtna | `oddadmix/lahgtna-omnivoice-v2` | 24000 |
| habibi | `SWivid/Habibi-TTS` | 24000 |
| egtts_v01 | `OmarSamir/EGTTS-V0.1` | 24000 |

---

### ASRConfig

Evaluation ASR model for quality assessment.

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| model_id | str | yes | `NAMAA-Space/EgypTalk-ASR-v2` | Must match `namespace/name`, non-empty |
| batch_size | int | yes | 6 | [1, 16] |
| device | str | no | inherited from gpu.device | "cuda" or "cpu" |
| mixed_precision | bool | no | false | — |

---

### QualityThresholdConfig

Numeric boundaries governing automatic accept/reject decisions.

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| max_absolute_wer | float | yes | 0.30 | [0.0, 1.0] |
| max_wer_degradation | float | yes | 0.15 | [0.0, 1.0] |
| min_duration_sec | float | yes | 1.0 | > 0.0 |
| max_duration_sec | float | yes | 30.0 | > min_duration_sec |
| max_silence_ratio | float | yes | 0.3 | [0.0, 1.0] |

**Cross-field invariants**:
- `min_duration_sec < max_duration_sec`
- `max_absolute_wer >= max_wer_degradation` (warning if violated — not an error since it may be intentional for strict filtering)

---

### SynthesisConfig

Settings controlling TTS synthesis behaviour.

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| workers | int | yes | 2 | [1, 8] |
| batch_size | int | yes | 1 | ≥ 1 |
| retries | int | yes | 3 | [1, 10] |
| caching | bool | yes | true | — |
| max_tokens | int | yes | 500 | > 0 |

---

### AcceptanceRulesConfig

Boolean flags and numeric limits for fully automated accept/reject decisions.

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| auto_accept | bool | yes | true | — |
| require_duration_check | bool | yes | true | — |
| require_silence_check | bool | yes | true | — |
| require_wer_check | bool | yes | true | — |
| require_degradation_check | bool | yes | true | — |

---

### GPUConfig

GPU device and memory management settings.

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| device | str | yes | "cuda" | "cuda" or "cpu" |
| max_memory_gb | int | yes | 14 | [8, 64] |
| auto_batch_size | bool | yes | true | — |
| fallback_to_cpu | bool | yes | true | — |

**State transitions**: At startup, if `device` is "cuda" but no GPU is available, the system either falls back to "cpu" (if `fallback_to_cpu` is true) or reports an error and exits.

---

## Validation Rules Summary

### Per-Field Validation

All validation rules are defined above in each entity's field table. They cover:
- Type checking (int, float, str, bool, list)
- Range constraints (min/max values)
- Pattern matching (Hugging Face identifier format)
- Uniqueness (TTS model names)
- Cardinality (exactly 4 TTS models)

### Cross-Field Validation

| Rule | Level | Check | Message Template |
|------|-------|-------|------------------|
| CF-001 | error | `quality.min_duration_sec >= quality.max_duration_sec` | "min_duration_sec ({min}) must be less than max_duration_sec ({max})" |
| CF-002 | warning | `quality.max_absolute_wer < quality.max_wer_degradation` | "max_absolute_wer ({abs}) is less than max_wer_degradation ({deg}) — this will reject all samples where degradation exceeds absolute WER" |
| CF-003 | error | `tts_models` contains duplicate `name` values | "TTS model names must be unique; duplicate found: {name}" |
| CF-004 | error | `len(tts_models) != 4` | "Exactly 4 TTS models required; found {count}" |
| CF-005 | warning | `gpu.device == "cuda"` and `gpu.max_memory_gb < 12` and `synthesis.workers > 1` | "High worker count ({workers}) with limited GPU memory ({memory} GB) may cause OOM" |

### Startup Validation

| Rule | Level | Check | Message Template |
|------|-------|------|------------------|
| SV-001 | error | Configuration file does not exist | "Configuration file not found: {path}" |
| SV-002 | error | Configuration file has syntax errors | "Configuration file syntax error: {details}" |
| SV-003 | error | Required section is missing | "Required section '{section}' is missing from configuration" |
| SV-004 | warning | `gpu.device` is "cuda" but CUDA is not available | "CUDA device configured but not available; {fallback_action}" |
| SV-005 | error | Unknown field name in configuration | "Unknown field '{field}' — did you mean '{suggestion}'?" |
