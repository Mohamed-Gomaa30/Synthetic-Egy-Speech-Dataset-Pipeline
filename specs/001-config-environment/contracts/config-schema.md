# Configuration Schema Contract

**Feature**: 001-config-environment
**Date**: 2026-05-11

## Purpose

This contract defines the schema that `config.yaml` MUST satisfy for the pipeline to start. All consumer phases depend on this contract. Any breaking change to this schema requires updating all consumers.

## File Contract

- **Location**: Project root directory
- **Filename**: `config.yaml`
- **Format**: YAML 1.1 (compatible with PyYAML `safe_load`)
- **Encoding**: UTF-8
- **Consumers**: All 5 pipeline phases (Phase 1–5) load this file at startup

## Section Structure

The file MUST contain exactly these top-level sections (keys), no more and no less:

```yaml
source:       { ... }    # SourceDatasetConfig
tts_models:   [ ... ]    # List of exactly 4 TTSModelConfig entries
asr:          { ... }    # ASRConfig
quality:      { ... }    # QualityThresholdConfig
synthesis:    { ... }    # SynthesisConfig
acceptance:   { ... }    # AcceptanceRulesConfig
gpu:          { ... }    # GPUConfig
```

Optional top-level key:
```yaml
hf_token:     str        # Hugging Face authentication token (can also be set via HF_TOKEN env var)
```

## Section Contracts

### source

```yaml
source:
  dataset_id:    <string, required>   # Hugging Face dataset identifier (namespace/name)
  split:         <string, default="train">
  sample_limit:  <int or null, default=null>   # If set, must be > 0
  text_column:   <string, default="text">
  audio_column:  <string, default="audio">
```

**Consumer guarantee**: Phase 1 (Prompt Extraction) reads `source.dataset_id`, `source.split`, `source.sample_limit`, `source.text_column`, `source.audio_column`.

### tts_models

```yaml
tts_models:
  - name:        <string, required>   # Unique model name
    model_id:    <string, required>   # Hugging Face model identifier (namespace/name)
    sample_rate: <int, required>      # Must be one of [16000, 22050, 24000, 44100, 48000]
    device:      <string, optional>   # Overrides gpu.device if set. "cuda" or "cpu"
  # ... exactly 4 entries
```

**Consumer guarantee**: Phase 2 (TTS Synthesis) iterates over this list sequentially. Phase 3 (Quality Assessment) and Phase 4 (Export) reference each entry by `name`.

### asr

```yaml
asr:
  model_id:         <string, required>   # Hugging Face model identifier
  batch_size:       <int, default=6>     # Range [1, 16]
  device:           <string, optional>   # Overrides gpu.device if set
  mixed_precision:  <bool, default=false>
```

**Consumer guarantee**: Phase 3 (Quality Assessment) loads the ASR model specified by `asr.model_id`.

### quality

```yaml
quality:
  max_absolute_wer:     <float, required>   # Range [0.0, 1.0], default 0.30
  max_wer_degradation:  <float, required>   # Range [0.0, 1.0], default 0.15
  min_duration_sec:     <float, required>   # > 0.0, default 1.0
  max_duration_sec:     <float, required>   # > min_duration_sec, default 30.0
  max_silence_ratio:    <float, required>   # Range [0.0, 1.0], default 0.3
```

**Consumer guarantee**: Phase 3 (Quality Assessment) uses these values for every accept/reject decision. Phase 4 (Export) includes these thresholds in `dataset_info.json` for reproducibility.

### synthesis

```yaml
synthesis:
  workers:     <int, required>     # Range [1, 8], default 2
  batch_size:  <int, required>     # >= 1, default 1
  retries:     <int, required>     # Range [1, 10], default 3
  caching:     <bool, required>    # default true
  max_tokens:  <int, required>     # > 0, default 500
```

**Consumer guarantee**: Phase 2 (TTS Synthesis) uses `workers` for concurrency, `retries` for error handling, `caching` for skip-completed logic, and `max_tokens` for sentence splitting.

### acceptance

```yaml
acceptance:
  auto_accept:              <bool, required>   # default true
  require_duration_check:   <bool, required>   # default true
  require_silence_check:    <bool, required>   # default true
  require_wer_check:        <bool, required>   # default true
  require_degradation_check: <bool, required>  # default true
```

**Consumer guarantee**: Phase 3 (Quality Assessment) reads these flags to determine which checks to apply. When `auto_accept` is false, no samples are accepted regardless of other flags.

### gpu

```yaml
gpu:
  device:          <string, required>   # "cuda" or "cpu", default "cuda"
  max_memory_gb:   <int, required>      # Range [8, 64], default 14
  auto_batch_size: <bool, required>     # default true
  fallback_to_cpu: <bool, required>     # default true
```

**Consumer guarantee**: Phase 2 and Phase 3 use `gpu.device` as default device. Phase 2 uses `gpu.max_memory_gb` for memory monitoring and `gpu.auto_batch_size` for dynamic batch sizing.

## Breaking Change Policy

A change is **breaking** if any of the following:
- A required field is removed or renamed
- A field's type changes (e.g., int → str)
- A field's validation range narrows (e.g., max_absolute_wer max goes from 1.0 to 0.5)
- A new required field is added without a default
- The number of required TTS models changes from 4

A change is **non-breaking** if:
- A new optional field with a default is added
- A field's validation range widens
- A new section is added (consumers ignore unknown sections if `extra` handling is permissive)

## Example: Complete Default Configuration

```yaml
source:
  dataset_id: "MohamedGomaa30/Egyptian-Speech-Audio-Text-1k"
  split: "train"
  sample_limit: null
  text_column: "text"
  audio_column: "audio"

tts_models:
  - name: "chatterbox_egyptian"
    model_id: "oddadmix/chatterbox-egyptian-v0"
    sample_rate: 24000
  - name: "lahgtna"
    model_id: "oddadmix/lahgtna-omnivoice-v2"
    sample_rate: 24000
  - name: "habibi"
    model_id: "SWivid/Habibi-TTS"
    sample_rate: 24000
  - name: "egtts_v01"
    model_id: "OmarSamir/EGTTS-V0.1"
    sample_rate: 24000

asr:
  model_id: "NAMAA-Space/EgypTalk-ASR-v2"
  batch_size: 6
  mixed_precision: false

quality:
  max_absolute_wer: 0.30
  max_wer_degradation: 0.15
  min_duration_sec: 1.0
  max_duration_sec: 30.0
  max_silence_ratio: 0.3

synthesis:
  workers: 2
  batch_size: 1
  retries: 3
  caching: true
  max_tokens: 500

acceptance:
  auto_accept: true
  require_duration_check: true
  require_silence_check: true
  require_wer_check: true
  require_degradation_check: true

gpu:
  device: "cuda"
  max_memory_gb: 14
  auto_batch_size: true
  fallback_to_cpu: true
```
