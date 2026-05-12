# Quickstart: Phase 0 — Configuration & Environment

**Feature**: 001-config-environment
**Date**: 2026-05-11

## Prerequisites

- Python 3.11+
- NVIDIA T4 16GB GPU (or compatible GPU with >= 8 GB VRAM)
- CUDA toolkit installed (for GPU mode)
- Hugging Face account with access token (for gated models/datasets)

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

This installs PyYAML, Pydantic, and all other pipeline dependencies.

### 2. Set Hugging Face Token

```bash
export HF_TOKEN="hf_your_token_here"
```

Or add it to `config.yaml` under the `hf_token` key. The environment variable takes precedence.

### 3. Create Configuration File

Copy the default configuration to the project root:

```bash
cp config.example.yaml config.yaml
```

Edit `config.yaml` to match your environment. The default values are optimised for an NVIDIA T4 16GB GPU with FP32 precision.

### 4. Validate Configuration

Before running the pipeline, verify your configuration is valid:

```bash
python -m src.config.validator config.yaml
```

If the configuration is valid, the command exits with code 0 and prints:

```
Configuration valid: 7 sections, 4 TTS models, 50 parameters
```

If there are errors, all errors are printed and the command exits with code 1:

```
Error in 'quality.max_absolute_wer': value 1.5 is not in range [0.0, 1.0]
Error in 'source.dataset_id': field is required but empty
2 configuration errors found. Fix them and re-run.
```

### 5. Run the Pipeline

```bash
python run_pipeline.py
```

The pipeline loads and validates `config.yaml` at startup. If validation fails, it exits immediately before any GPU work begins.

## Common Tasks

### Change a Quality Threshold

Edit `config.yaml` and adjust the value:

```yaml
quality:
  max_absolute_wer: 0.35    # was 0.30
```

Re-run the pipeline. The new threshold takes effect immediately.

### Switch to CPU Mode

If no GPU is available:

```yaml
gpu:
  device: "cpu"
  fallback_to_cpu: true
```

Synthesis will be slower but functional.

### Use a Different TTS Model

Replace a model entry in the `tts_models` list:

```yaml
tts_models:
  - name: "my_custom_model"
    model_id: "my-org/my-egyptian-tts"
    sample_rate: 24000
  # ... keep the other 3 entries
```

### Limit the Dataset Size

For quick testing, limit the number of samples:

```yaml
source:
  sample_limit: 10
```

### Disable Specific Quality Checks

For debugging, you can disable individual checks:

```yaml
acceptance:
  require_duration_check: false
  require_silence_check: false
```

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| "Configuration file not found" | `config.yaml` not in project root | Create or copy the file |
| "CUDA device configured but not available" | No GPU detected | Set `gpu.device: "cpu"` or ensure CUDA is installed |
| "Unknown field 'quailty'" | Typo in section name | Fix the typo (validator suggests similar names) |
| "min_duration_sec must be less than max_duration_sec" | Inverted duration bounds | Swap or adjust the values |
| "Exactly 4 TTS models required" | Wrong number of model entries | Add or remove entries to have exactly 4 |
