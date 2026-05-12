# Research: Phase 0 — Configuration & Environment

**Feature**: 001-config-environment
**Date**: 2026-05-11
**Status**: Complete

## Research Tasks

### R1: Hugging Face Resource Identifiers for Egyptian Arabic

**Decision**: Use verified Hugging Face identifiers for all pipeline resources.

**Rationale**: The PLAN.md references four TTS models, one ASR model, and a benchmark Space. Research confirms the exact identifiers and reveals important caveats.

**Verified Identifiers**:

| Resource | HF Identifier | Status | Sample Rate | Notes |
|----------|---------------|--------|-------------|-------|
| Source Dataset | `MohamedGomaa30/Egyptian-Speech-Audio-Text-1k` | User-specified | — | Egyptian Arabic speech-audio-text dataset, 1k samples |
| Chatterbox-Egyptian | `oddadmix/chatterbox-egyptian-v0` | User-specified | 24 kHz | Chatterbox-based Egyptian Arabic TTS |
| Lahgtna | `oddadmix/lahgtna-omnivoice-v2` | User-specified | 24 kHz | Multi-dialect Arabic TTS, OmniVoice-based (0.6B params), newer architecture. Supports Egyptian + 17 other dialects. |
| Habibi | `SWivid/Habibi-TTS` | User-specified | 24 kHz | Habibi TTS model |
| EGTTS V0.1 | `OmarSamir/EGTTS-V0.1` | User-specified | 24 kHz | Built on XTTS v2 architecture, requires Coqui TTS package. Requires speaker reference audio. |
| EgypTalk-ASR-v2 | `NAMAA-Space/EgypTalk-ASR-v2` | Verified | 16 kHz | FastConformer Hybrid Large, 200+ hours Egyptian Arabic, requires NVIDIA NeMo, CC-BY-4.0 |
| TTS Benchmark | `silma-ai/opensource-arabic-tts-benchmark` | Verified | N/A | This is a Hugging Face Space (not a model/dataset). Benchmarks and compares Arabic TTS models. |

**Key Concern**: The Habibi model is now `SWivid/Habibi-TTS` (user-specified), replacing the previously problematic `Mosescreates/habibi-tts-mlx-egy` which had no documentation. The quality filter will still catch any poor-quality output through WER degradation checks.

**Recommendation**: All four TTS model identifiers are now user-specified and final. The pipeline's automated quality assessment (Phase 3) will catch any poor-quality output through WER degradation checks.

**Alternatives Considered**:
- Removing the model slot entirely — rejected because the PLAN explicitly calls for four models and the quality filter handles bad models gracefully

---

### R2: Configuration File Format

**Decision**: Use YAML as the configuration file format.

**Rationale**: The PLAN.md and constitution explicitly name `config.yaml`. YAML is human-readable, supports comments, and is the standard for ML pipeline configuration. The pipeline never needs to write back to the file, so round-trip fidelity is irrelevant.

**Implementation Choice**: Use PyYAML with `safe_load()` exclusively to prevent arbitrary code execution. PyYAML is faster, ubiquitous, and every validation library interoperates with the plain dicts it produces. `ruamel.yaml` is unnecessary since no round-trip editing is required.

**Alternatives Considered**:
- TOML — rejected because PLAN.md explicitly specifies YAML and TOML lacks native multi-document support
- JSON — rejected because no comment support, less human-readable
- `ruamel.yaml` — rejected because round-trip fidelity adds overhead with no benefit for read-only config loading

---

### R3: Configuration Schema Validation Approach

**Decision**: Use Pydantic models for schema validation.

**Rationale**: The configuration has ~50 parameters across 7 sections. Pydantic naturally maps to this structure with 7 nested models as fields of a root `PipelineConfig` model. Benefits:
- Built-in validators handle ranges (`ge=0.0, le=1.0`), required vs optional, defaults, and custom cross-field validation
- `model_validate()` produces structured `ValidationError` with exact field path, rejected value, and expected constraint
- `extra='forbid'` catches typos in configuration keys
- `SecretStr` type for Hugging Face token prevents accidental logging
- Type hints give IDE autocomplete on every configuration field throughout the codebase

**Alternatives Considered**:
- JSON Schema — rejected because it's verbose, language-agnostic (no Python type safety), and doesn't integrate with the codebase as naturally
- Cerberus — rejected because dict-based schemas lack type safety and IDE support
- Python dataclasses + manual validation — rejected because of high boilerplate and scattered validation logic
- Manual validation functions — rejected because they're fragile, untestable at scale, and produce poor error messages

---

### R4: Configuration Loading and Distribution Pattern

**Decision**: Use dependency injection — pass the validated `PipelineConfig` object to each pipeline phase's constructor.

**Rationale**: Each phase declares its config dependency explicitly in `__init__(self, config: PipelineConfig)`. This is:
- Testable: swap config for test fixtures
- Explicit: no hidden global state
- Simple: trivial for ~5 pipeline phases
- Fail-fast: if any phase object exists, config is already validated

**Startup Flow**:
1. `load_config(path)` reads YAML file with PyYAML `safe_load()`
2. Parse dict into `PipelineConfig.model_validate(dict)`
3. If validation fails, print all errors and exit immediately
4. Pass validated config to each pipeline phase constructor

**Environment Variable Overrides**: Define an explicit mapping of `ENV_VAR → config_key` and deep-merge set environment variables into the dict before validation. For `HF_TOKEN`, use `SecretStr` so it never appears in logs.

**Alternatives Considered**:
- Module-level singleton — rejected because hidden global state makes testing difficult
- `functools.cache` on a loader function — rejected because it's a singleton in disguise
- Convention-based env vars (`CFG_SECTION__KEY`) — rejected because it's not auditable or documentable

---

### R5: Error Reporting for Configuration Validation

**Decision**: Report all validation errors at once with contextual messages, then exit.

**Rationale**: A 50-parameter configuration file means users may have multiple errors. Reporting one error at a time forces tedious fix-reload cycles. Pydantic's `ValidationError` naturally collects all errors before raising.

**Error Format**:
```
Configuration error in 'quality.max_absolute_wer': value 1.5 is not in range [0.0, 1.0]
Configuration error in 'source.sample_limit': value -10 must be a positive integer
Configuration error in 'quality.min_duration_sec': value 10.0 conflicts with max_duration_sec (5.0)
Configuration error in unknown field 'quailty' — did you mean 'quality'?
```

**Principles**:
- Report ALL errors, not just the first
- Include the field path, the invalid value, and the expected constraint
- Detect and report conflicting parameters (e.g., min > max) as a separate error category
- Fuzzy-match unknown field names against valid names for helpful suggestions
- Prefix all errors with the configuration file path

---

### R6: Default Parameter Values for T4 16GB

**Decision**: Use constitution-specified defaults optimised for NVIDIA T4 16GB with FP32.

**Rationale**: The constitution and PLAN.md provide explicit default values that have been calculated to stay within the T4 16GB memory budget (~10-12 GB used, 2 GB headroom).

**Default Values from Constitution**:

| Section | Parameter | Default | Constraint |
|---------|-----------|---------|------------|
| Quality | max_absolute_wer | 0.30 | [0.0, 1.0] |
| Quality | max_wer_degradation | 0.15 | [0.0, 1.0] |
| Quality | min_duration_sec | 1.0 | > 0 |
| Quality | max_duration_sec | 30.0 | > min_duration_sec |
| Quality | max_silence_ratio | 0.3 | [0.0, 1.0] |
| Synthesis | workers | 2 | [1, 4] |
| Synthesis | batch_size | 1 | ≥ 1 |
| Synthesis | retries | 3 | [1, 10] |
| Synthesis | caching | true | boolean |
| Synthesis | max_tokens | 500 | > 0 |
| ASR | batch_size | 6 | [1, 16] |
| ASR | mixed_precision | false | boolean |
| GPU | device | "cuda" | "cuda" or "cpu" |
| GPU | max_memory_gb | 14 | [8, 16] |
| GPU | auto_batch_size | true | boolean |
| GPU | fallback_to_cpu | true | boolean |

---

### R7: Cross-Field Validation Rules

**Decision**: Implement cross-field validation for parameter conflicts.

**Rationale**: Some configuration parameters are valid individually but invalid in combination. The validator must detect these before pipeline execution.

**Conflict Detection Rules**:

| Conflict | Check | Error Message |
|----------|-------|---------------|
| Duration bounds inverted | `min_duration_sec > max_duration_sec` | "min_duration_sec ({min}) must be less than max_duration_sec ({max})" |
| WER thresholds illogical | `max_absolute_wer < max_wer_degradation` | "max_absolute_wer ({abs}) should be >= max_wer_degradation ({deg}) to avoid rejecting all samples" |
| GPU memory too low | `max_memory_gb < 8` | "GPU max_memory_gb ({val}) is below minimum recommended (8 GB)" |
| Workers exceed memory | Workers > 1 when GPU memory < 12 GB | Warning: "High worker count with limited GPU memory may cause OOM" |

**Alternatives Considered**:
- No cross-field validation — rejected because conflicting parameters cause silent failures or misleading results during expensive GPU computation
- Post-hoc validation during pipeline execution — rejected because it wastes GPU time on invalid configurations
