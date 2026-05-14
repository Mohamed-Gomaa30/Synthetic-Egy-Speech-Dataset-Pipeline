# Quickstart: Phase 4 — Training-Ready Export

## Prerequisites

Phase 4 requires the outputs of Phase 2+3:
- `data/quality.jsonl` — evaluation results for all `(prompt_id, model_name)` pairs
- `data/prompts.jsonl` — prompt list with text and original audio paths
- `audio/*.wav` — synthetic audio files
- `config.yaml` — pipeline configuration (with new `export` section)

## Running the Export Phase

```bash
python -m src.export.runner
```

Or programmatically:

```python
from src.config.loader import load_config
from src.export import run_export

config = load_config("config.yaml")
summary = run_export(config)
print(summary)
```

## Configuration

Add the `export` section to `config.yaml`:

```yaml
export:
  output_dir: "training_dataset"
  sample_size: 50
  include_training_manifest: true
```

| Parameter | Default | Description |
|-----------|---------|-------------|
| output_dir | `training_dataset` | Directory for all export outputs |
| sample_size | 50 | Number of audio-text pairs in sample subsets |
| include_training_manifest | true | Whether to generate simplified training_manifest.jsonl |

## Output Structure

```
training_dataset/
├── best_selection.jsonl        # Primary: one best sample per prompt
├── model_comparison.jsonl      # Secondary: all models per prompt
├── training_manifest.jsonl     # Simplified: id + text + audio_path
├── dataset_info.json           # Aggregate statistics
├── tables/
│   ├── per_model_comparison.csv
│   └── best_selection_stats.csv
└── samples/
    ├── best_selected/          # 50 best-selected audio-text pairs
    │   ├── metadata.jsonl
    │   └── *.wav
    └── all_models/             # 50 prompt groups, all models
        ├── egy_0001/
        │   ├── metadata.json
        │   └── *.wav
        └── ...
```

## Quick Validation

After running, verify the output:

```bash
# Count entries
wc -l training_dataset/best_selection.jsonl
wc -l training_dataset/model_comparison.jsonl

# Check a sample entry
head -1 training_dataset/best_selection.jsonl | python -m json.tool

# Verify CSV tables
head -3 training_dataset/tables/per_model_comparison.csv

# Check aggregate stats
python -m json.tool training_dataset/dataset_info.json
```

## Integration with Hugging Face Upload

The `training_dataset/` directory is structured for direct upload:

```bash
huggingface-cli upload your-username/egyptian-stt-dataset training_dataset/
```

The `best_selection.jsonl` is the primary dataset file for STT fine-tuning. Load it with:

```python
from datasets import load_dataset
ds = load_dataset("json", data_files="training_dataset/best_selection.jsonl")
```

## Re-running

The export phase is idempotent — re-running overwrites all output files. No resume logic is needed because the phase completes in seconds.
