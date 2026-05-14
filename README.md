# Egyptian Arabic Synthetic Speech Data Pipeline (SSDP)

A production-grade pipeline for evaluating and selecting high-quality Egyptian Arabic TTS models. The pipeline extracts prompts from a source dataset, synthesizes audio using multiple TTS models, evaluates quality using ASR-based metrics, exports a curated training dataset, and uploads it to Hugging Face.

## Table of Contents

- [Architecture](#architecture)
- [Features](#features)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Pipeline Stages](#pipeline-stages)
- [Uploading to Hugging Face](#uploading-to-hugging-face)
- [Output Artifacts](#output-artifacts)
- [Resumability](#resumability)
- [Quality Metrics & Selection](#quality-metrics--selection)
- [Egyptian Dialect Decisions](#egyptian-dialect-decisions)
- [Development](#development)
- [Testing](#testing)
- [Results (1000 Prompts)](#results-1000-prompts)
- [License](#license)

## Architecture

```mermaid
graph TD
    A[Source Dataset] --> B[Extraction Stage]
    B --> C[data/prompts.jsonl]
    C --> D[Synthesis & Evaluation Stage]
    D --> E[data/manifest.jsonl & quality.jsonl]
    E --> F[Export Stage]
    F --> G[output/ — best selection, tables, samples]
    F --> H[hf_dataset/ — audio + metadata]
    H --> I[Hugging Face Upload]
    J[Config] --> B
    J --> D
    J --> F
    K[CLI] --> L[Orchestrator]
    L --> B
    L --> D
    L --> F
    L --> M[Structured Logging]
    L --> N[Pipeline Report]
```

## Features

- **Multi-Model Evaluation**: Compare 4 TTS models (Chatterbox Egyptian, Lahgtna, Habibi, EGTTS) side-by-side
- **Quality-First Selection**: Automatic best-audio selection based on WER degradation, MOS, CER tiebreaks
- **Resumable Execution**: Checkpoint-based resumption via JSONL scanning after interruptions
- **Structured Logging**: JSONL event logs for full traceability
- **GPU Optimization**: Sequential model processing to fit Tesla T4 (16GB); CPU fallback
- **Egyptian Dialect Fidelity**: Egyptian-specific ASR (EgypTalk-ASR-v2) and text normalization
- **Hugging Face Export**: One-command upload of curated dataset with audio tracked via Git LFS

## Installation

### Prerequisites

- Python 3.11+
- NVIDIA GPU with 16GB+ VRAM (recommended) or CPU fallback
- 10GB+ free disk space

### Setup

```bash
git clone https://github.com/Mohamed-Gomaa30/Synthetic-Speech-Data-Pipeline.git
cd SSDP

python -m venv venv
source venv/bin/activate

pip install -r requirements.txt

cp config.example.yaml config.yaml
# Edit config.yaml with your settings

# For HF upload, add your token to .env
echo 'HUGGINGFACE_TOKEN = "hf_..."' >> .env
```

## Quick Start

```bash
# Run the full pipeline (extraction → synthesis → export)
python run_pipeline.py

# Run a single stage
python run_pipeline.py --stage prompts
python run_pipeline.py --stage tts_eval
python run_pipeline.py --stage export

# Force re-run (bypass checkpoints)
python run_pipeline.py --force

# Override output/log directories
python run_pipeline.py --output-dir ./results --log-dir ./logs
```

## Configuration

The pipeline is configured via `config.yaml`. Key sections:

```yaml
source:
  dataset_id: "MohamedGomaa30/Egyptian-Speech-Audio-Text-1k"
  split: "train"
  sample_limit: 1000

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

quality:
  max_absolute_wer: 0.30
  max_wer_degradation: 0.15
  min_duration_sec: 1.0
  max_duration_sec: 30.0
  max_silence_ratio: 0.3

orchestration:
  log_dir: "logs"
  report_path: "data/pipeline_report.json"
  progress_interval: 100
  force_rerun: false
```

## Pipeline Stages

### 1. Extraction (`prompts`)

Extracts text prompts and original audio from the source dataset.

- **Input**: Hugging Face dataset (`MohamedGomaa30/Egyptian-Speech-Audio-Text-1k`)
- **Output**: `data/prompts.jsonl`, `audio/originals/*.wav`
- Resumable via existing prompt IDs

### 2. Synthesis & Evaluation (`tts_eval`)

Synthesizes audio per TTS model and evaluates quality. Models are processed **sequentially** (one at a time) to avoid GPU OOM.

- **Input**: `data/prompts.jsonl`
- **Output**: `data/manifest.jsonl`, `data/quality.jsonl`, `audio/*.wav`
- For each model: load → synthesize → transcribe (EgypTalk-ASR-v2) → compute WER/CER/MOS/MCD → accept/reject → unload
- Resumable: skips already-synthesized and evaluated entries

### 3. Export (`export`)

Selects best model per prompt and generates all output artifacts.

- **Input**: `data/quality.jsonl`, `data/prompts.jsonl`, `data/manifest.jsonl`
- **Output**: `output/` (best selection, comparison tables, samples, dataset info) + `hf_dataset/` (audio + metadata.jsonl)
- Selection criteria: lowest WER degradation → highest MOS tiebreak → lowest CER tiebreak → alphabetical
- Copies best `.wav` files into `hf_dataset/audio/`
- Writes `hf_dataset/metadata.jsonl` with `id`, `text`, `audio_path`, `model`, `mcd`
- Creates `hf_dataset/.gitattributes` for Git LFS

## Uploading to Hugging Face

The upload step is **separate** from the pipeline — run it after the export stage completes:

```bash
# Token is read from .env or HUGGINGFACE_TOKEN env var
python upload_hf.py
```

This uploads `hf_dataset/` to [MohamedGomaa30/Synthetic-Egy-Speech-Data-Pipeline](https://huggingface.co/datasets/MohamedGomaa30/Synthetic-Egy-Speech-Data-Pipeline).

**HF Dataset format**:

```
hf_dataset/
├── .gitattributes          # *.wav tracked via Git LFS
├── metadata.jsonl          # {id, text, audio_path, model, mcd}
└── audio/
    ├── egy_0001_lahgtna.wav
    ├── egy_0002_chatterbox_egyptian.wav
    └── ...
```

## Output Artifacts

### Data Files

| File | Description |
|------|-------------|
| `data/prompts.jsonl` | Extracted prompts with normalized text |
| `data/manifest.jsonl` | Synthesis metadata (duration, path, model) |
| `data/quality.jsonl` | Quality metrics (WER, CER, MOS, MCD, acceptance) |
| `data/failed.jsonl` | Failed synthesis attempts with errors |

### Export Artifacts

| File | Description |
|------|-------------|
| `output/best_selection.jsonl` | Best model per prompt with selection reason |
| `output/model_comparison.jsonl` | Per-prompt comparison across all models |
| `output/training_manifest.jsonl` | Training-ready manifest |
| `output/tables/per_model_comparison.csv` | Aggregated per-model stats |
| `output/tables/best_selection_stats.csv` | Selection reason breakdown |
| `output/model_comparison_summary.json` | Summary of model metrics + best selections |
| `output/dataset_info.json` | Dataset metadata and summary |
| `output/samples/` | Sample audio for manual QA |
| `output/<model>/` | Per-model exports with samples |

### HF Dataset

| File | Description |
|------|-------------|
| `hf_dataset/metadata.jsonl` | 1000 entries: `id`, `text`, `audio_path`, `model`, `mcd` |
| `hf_dataset/audio/*.wav` | Best-selection audio files (Git LFS) |
| `hf_dataset/.gitattributes` | LFS tracking rule for `*.wav` |

### Logs & Reports

| File | Description |
|------|-------------|
| `logs/pipeline.log` | Structured JSONL event log |
| `data/pipeline_report.json` | Pipeline execution summary |

## Resumability

The pipeline is fully resumable after interruption:

1. **Checkpoint Scanning**: On startup, scans existing JSONL files to determine completed work
2. **Corruption Detection**: Detects and regenerates corrupted JSONL files
3. **Stage-Level Resumption**: Each stage can be run independently via `--stage`
4. **Force Re-run**: `--force` bypasses all checkpoints

```bash
# Pipeline interrupted during synthesis
python run_pipeline.py          # Resume (skips completed prompts)

# Force re-run synthesis stage only
python run_pipeline.py --stage tts_eval --force
```

## Quality Metrics & Selection

### Acceptance Criteria

A sample is **accepted** if it passes all enabled checks:

| Check | Threshold | Config Key |
|-------|-----------|------------|
| Absolute WER | ≤ 0.30 | `quality.max_absolute_wer` |
| WER Degradation | ≤ 0.15 | `quality.max_wer_degradation` |
| Duration | 1.0–30.0 s | `quality.min/max_duration_sec` |
| Silence Ratio | ≤ 0.30 | `quality.max_silence_ratio` |

### Best Selection Algorithm

For each prompt, the best model is selected by:

1. Among **accepted** entries with `wer_degradation` → pick **lowest**
2. Tiebreak: **highest MOS** → **lowest CER** → **alphabetical model name**
3. If no accepted entry has `wer_degradation` → accepted entry with **lowest `synth_wer`**
4. If no accepted entries at all → any entry with **lowest `synth_wer`**

### Metrics

- **WER** (Word Error Rate): ASR transcription accuracy. Lower = better.
- **CER** (Character Error Rate): Character-level accuracy for Arabic script.
- **MOS** (Mean Opinion Score): Predicted quality via UTMOSv2. Higher = better.
- **MCD** (Mel Cepstral Distortion): Spectral similarity to original. Lower = closer match.

## Egyptian Dialect Decisions

### Text Normalization

- Preserves Egyptian Arabic phonetic characteristics
- Removes diacritics (tashkeel) for consistency
- Normalizes alef/yeh variants
- Keeps dialect-specific vocabulary intact

### ASR Model

Uses **EgypTalk-ASR-v2** specifically trained on Egyptian Arabic — better recognition of dialect-specific phonemes and vocabulary.

### TTS Models

| Model | Description |
|-------|-------------|
| **Chatterbox Egyptian** | Fine-tuned on Egyptian data |
| **Lahgtna** | Multi-dialect Arabic with Egyptian support |
| **Habibi** | General Arabic TTS |
| **EGTTS V0.1** | Egyptian-specific TTS (tuned: temp 0.2, rep_penalty 2.0, top_k 50, top_p 0.9) |

### Quality Thresholds

Calibrated for Egyptian Arabic — higher WER tolerance (0.30) due to dialect complexity; degradation threshold (0.15) ensures synthesis quality does not fall far below original.

## Development

### Project Structure

```
SSDP/
├── src/
│   ├── pipeline/          # Orchestration, checkpoint, logging, reporter
│   ├── config/            # Configuration schema & validation
│   ├── extraction/        # Dataset extraction
│   ├── synthesis/         # TTS synthesis (per-model wrappers)
│   ├── evaluation/        # Quality evaluation (WER, CER, MOS, MCD)
│   └── export/            # Best selection, tables, HF dataset generation
│
├── hf_dataset/            # Generated HF dataset (audio + metadata)
├── output/                # Export artifacts (best selection, tables, samples)
├── data/                  # Intermediate JSONL files & cache
├── audio/                 # Synthesized audio files
├── config.yaml            # Pipeline configuration
├── run_pipeline.py        # CLI entry point
├── upload_hf.py           # Standalone HF upload script
├── TTS_COMPARISON_REPORT.md
└── README.md
```

### Adding a New TTS Model

1. Create `src/synthesis/tts_<model>.py` implementing the `TTSWrapper` interface
2. Register in `src/synthesis/tts_factory.py`
3. Add model entry to `config.yaml`

### Adding a New Quality Metric

1. Implement in `src/evaluation/`
2. Add to `src/evaluation/evaluator.py`
3. Update acceptance rules in `src/evaluation/acceptance.py`
4. Add to quality schema in `src/config/schema.py`

## Testing

```bash
# Unit tests (CPU-only)
pytest tests/unit/

# Integration tests (requires GPU)
pytest tests/integration/ -m gpu

# All tests
pytest tests/

# Coverage
pytest --cov=src/pipeline tests/unit/
```

## Results (1000 Prompts)

Full results in [TTS_COMPARISON_REPORT.md](TTS_COMPARISON_REPORT.md).

| Model | Samples | Accepted | Accept Rate | Avg WER | Avg MOS | Avg MCD | WER Degradation |
|-------|---------|----------|-------------|---------|---------|---------|-----------------|
| lahgtna | 1000 | 400 | 40.0% | 0.204 | 1.90 | 12.06 | -0.111 |
| chatterbox_egyptian | 999 | 301 | 30.1% | 0.377 | 1.30 | 12.93 | +0.062 |
| egtts_v01 | 988 | 181 | 18.3% | 0.400 | 1.26 | 11.82 | +0.088 |
| habibi | 1000 | 10 | 1.0% | 0.573 | 1.02 | 12.21 | +0.257 |

**Best selection**: 1000 entries → [MohamedGomaa30/Synthetic-Egy-Speech-Data-Pipeline](https://huggingface.co/datasets/MohamedGomaa30/Synthetic-Egy-Speech-Data-Pipeline)

## License

[Specify your license here]

## Citation

```bibtex
@software{egyptian_tts_pipeline,
  title={Egyptian Arabic Synthetic Speech Data Pipeline},
  author={Mohamed Gomaa Elsafy},
  year={2026},
  url={https://github.com/Mohamed-Gomaa30/Synthetic-Speech-Data-Pipeline}
}
```

## Acknowledgments

- Source dataset: [MohamedGomaa30/Egyptian-Speech-Audio-Text-1k](https://huggingface.co/datasets/MohamedGomaa30/Egyptian-Speech-Audio-Text-1k)
- ASR: [NAMAA-Space/EgypTalk-ASR-v2](https://huggingface.co/NAMAA-Space/EgypTalk-ASR-v2)
- MOS: [sarulab-speech/UTMOSv2](https://huggingface.co/sarulab-speech/UTMOSv2)
- TTS: [Chatterbox Egyptian](https://huggingface.co/oddadmix/chatterbox-egyptian-v0), [Lahgtna](https://huggingface.co/oddadmix/lahgtna-omnivoice-v2), [Habibi](https://huggingface.co/SWivid/Habibi-TTS), [EGTTS](https://huggingface.co/OmarSamir/EGTTS-V0.1)
