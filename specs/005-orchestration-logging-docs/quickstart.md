# Quickstart: Orchestration, Logging & Documentation

## Prerequisites

- Python 3.11+
- NVIDIA GPU (T4 16GB recommended) with CUDA
- Hugging Face token (for gated models/datasets)
- All prior phases (0-4) implemented

## Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Set Hugging Face token
export HF_TOKEN=your_token_here

# Verify configuration
python -c "from src.config.loader import load_config; load_config()"
```

## Running the Full Pipeline

```bash
# Run all stages from start to finish
python run_pipeline.py

# Run with a custom config
python run_pipeline.py --config my_config.yaml

# Force re-run (ignore checkpoints)
python run_pipeline.py --force
```

## Running a Single Stage

```bash
# Run only prompt extraction
python run_pipeline.py --stage prompts

# Run only synthesis + evaluation
python run_pipeline.py --stage tts_eval

# Run only export
python run_pipeline.py --stage export
```

## Overriding Output Paths

```bash
# Custom output and log directories
python run_pipeline.py --output-dir /data/output --log-dir /data/logs
```

## Resuming an Interrupted Run

```bash
# Simply re-run the same command — completed work is skipped automatically
python run_pipeline.py
```

## Monitoring Progress

```bash
# Watch the structured log in real time
tail -f logs/pipeline.log | jq .

# Check the final report
cat data/pipeline_report.json | jq .
```

## Running Tests

```bash
# Unit tests only (no GPU needed)
pytest tests/unit/ -v

# Integration tests (GPU required)
pytest tests/integration/ -v

# All tests
pytest -v

# Skip GPU-dependent tests
pytest -v -m "not gpu"
```

## Valid Stage Names

| Stage | CLI Name | Description |
|-------|----------|-------------|
| Prompt Extraction | `prompts` | Load HF dataset, normalise text, extract audio |
| TTS Synthesis + Quality Assessment | `tts_eval` | Synthesize + evaluate all prompts per model |
| Training-Ready Export | `export` | Best selection, model comparison, tables, samples |

## Key Output Files

| File | Stage | Description |
|------|-------|-------------|
| `data/prompts.jsonl` | prompts | Normalised text prompts with IDs |
| `data/manifest.jsonl` | tts_eval | Synthesis results per (id, model) |
| `data/quality.jsonl` | tts_eval | Quality metrics per (id, model) |
| `training_dataset/best_selection.jsonl` | export | Best model per prompt |
| `training_dataset/model_comparison.jsonl` | export | All models per prompt |
| `logs/pipeline.log` | orchestrator | Structured JSONL event log |
| `data/pipeline_report.json` | orchestrator | Summary report |
