# Quickstart: Phase 1 — Prompt Extraction

**Feature**: 002-prompt-extraction
**Date**: 2026-05-12

## Prerequisites

- Python 3.11+
- Phase 0 completed: `config.yaml` exists and validates (run `python -m src.config.validator config.yaml`)
- Hugging Face account with access token (set via `HF_TOKEN` env var or `hf_token` in config)
- `soundfile` package installed (`pip install soundfile`)

## Setup

### 1. Install Additional Dependencies

```bash
pip install soundfile
```

Or add `soundfile>=0.12` to `requirements.txt` if not already present.

### 2. Verify Configuration

Ensure `config.yaml` has the correct source dataset settings:

```yaml
source:
  dataset_id: "MohamedGomaa30/Egyptian-Speech-Audio-Text-1k"
  split: "train"
  sample_limit: null  # Process all ~1000 rows
  text_column: "text"
  audio_column: "audio"
```

Validate:

```bash
python -m src.config.validator config.yaml
```

### 3. Run Prompt Extraction

```bash
python -m src.extraction.loader
```

Or programmatically:

```python
from src.config.loader import load_config
from src.extraction.loader import extract_prompts

config = load_config()
count = extract_prompts(config)
print(f"Extracted {count} prompts")
```

### 4. Verify Output

Check that `data/prompts.jsonl` exists and has entries:

```bash
wc -l data/prompts.jsonl
head -2 data/prompts.jsonl
```

Check that audio files were extracted:

```bash
ls audio/originals/ | head -5
```

### 5. Test Resumability

Re-run the extraction — it should skip already-processed entries:

```bash
python -m src.extraction.loader
# Should report 0 new entries (all already processed)
```

## Common Tasks

### Process Only 10 Rows (Testing)

```yaml
source:
  sample_limit: 10
```

Re-run. Only the first 10 rows are processed.

### Process Full Dataset

```yaml
source:
  sample_limit: null
```

### Use a Different Dataset

```yaml
source:
  dataset_id: "another-org/another-egyptian-dataset"
  text_column: "transcription"
  audio_column: "speech"
```

### Start Fresh (Delete Outputs)

```bash
rm -f data/prompts.jsonl
rm -rf audio/originals/
```

Then re-run extraction.

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| "Failed to load dataset" | Dataset ID doesn't exist or no HF token | Verify dataset ID and set `HF_TOKEN` env var |
| "Column 'text' not found" | Column name mismatch in config | Check dataset's actual column names and update `text_column`/`audio_column` in config |
| "Split 'train' not found" | Dataset doesn't have a 'train' split | Check available splits and update `split` in config |
| No audio files extracted | Audio column contains pre-computed features, not raw audio | Verify the dataset's audio column contains audio bytes |
| Duplicate entries in prompts.jsonl | Appended manually or from a bug | Delete `data/prompts.jsonl` and re-run |
| Fewer entries than expected | Some rows filtered out (fewer than 2 Arabic letters) | Check warning logs for filtered row IDs |
