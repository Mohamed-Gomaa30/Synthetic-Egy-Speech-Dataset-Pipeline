# Data Model: Phase 4 — Training-Ready Export

## Entities

### QualityEntry (input — from `data/quality.jsonl`)

Read-only input entity produced by Phase 2+3. Not modified by Phase 4.

| Field | Type | Nullable | Description |
|-------|------|----------|-------------|
| id | string | No | Prompt identifier (e.g., `egy_0001`) |
| model | string | No | TTS model name (e.g., `chatterbox_egyptian`) |
| synth_wer | float | Yes | Synthetic WER against reference text |
| synth_cer | float | Yes | Synthetic CER against reference text |
| real_wer | float | Yes | Original recording WER against reference text |
| real_cer | float | Yes | Original recording CER against reference text |
| wer_degradation | float | Yes | `synth_wer - real_wer` (null if real_wer null) |
| cer_degradation | float | Yes | `synth_cer - real_cer` (null if real_cer null) |
| real_transcription | string | Yes | ASR transcription of original audio |
| synth_transcription | string | Yes | ASR transcription of synthetic audio |
| duration | float | Yes | Synthetic audio duration in seconds |
| silence_ratio | float | Yes | Fraction of audio that is silent |
| mos | float | Yes | Proxy Mean Opinion Score (1.0–5.0) |
| mcd | float | Yes | Mel Cepstral Distortion in dB |
| accepted | boolean | No | Whether sample passed all quality checks |

**Identity**: Composite key `(id, model)` — must be unique per entry (duplicates resolved by last-occurrence-wins).

---

### PromptEntry (input — from `data/prompts.jsonl`)

Read-only input entity produced by Phase 1. Used to resolve text and original audio path.

| Field | Type | Nullable | Description |
|-------|------|----------|-------------|
| id | string | No | Prompt identifier (e.g., `egy_0001`) |
| text | string | No | Normalised Egyptian Arabic text |
| original_audio_path | string | No | Local path to original human recording WAV |

**Identity**: `id` — unique per prompt.

---

### BestSelectionEntry (output — to `training_dataset/best_selection.jsonl`)

Primary training dataset entity. One entry per prompt, representing the single best synthetic sample.

| Field | Type | Nullable | Description |
|-------|------|----------|-------------|
| id | string | No | Prompt identifier |
| text | string | No | Egyptian Arabic text (from prompts.jsonl) |
| original_audio | string | No | Path to original human recording |
| real_wer | float | Yes | Original recording WER |
| real_cer | float | Yes | Original recording CER |
| best_model | string | No | Name of the selected TTS model |
| best_audio | string | No | Path to the best synthetic audio file |
| best_synth_wer | float | Yes | WER of the best synthetic sample |
| best_synth_cer | float | Yes | CER of the best synthetic sample |
| best_wer_degradation | float | Yes | WER degradation of the best sample |
| best_cer_degradation | float | Yes | CER degradation of the best sample |
| best_duration | float | Yes | Duration of the best synthetic audio |
| best_silence_ratio | float | Yes | Silence ratio of the best synthetic audio |
| best_mos | float | Yes | MOS of the best synthetic audio |
| best_mcd | float | Yes | MCD of the best synthetic audio |
| selection_reason | string | No | Which selection criterion was applied |

**Identity**: `id` — one entry per prompt.

**Selection reason values**: `lowest_wer_degradation` | `highest_mos_tiebreak` | `lowest_synth_cer_tiebreak` | `alphabetical_tiebreak` | `lowest_synth_wer_fallback` | `lowest_synth_wer_null_degradation`

---

### ModelComparisonEntry (output — to `training_dataset/model_comparison.jsonl`)

Full model comparison entity. One entry per prompt, with all models' results grouped.

| Field | Type | Nullable | Description |
|-------|------|----------|-------------|
| id | string | No | Prompt identifier |
| text | string | No | Egyptian Arabic text (from prompts.jsonl) |
| original_audio | string | No | Path to original human recording |
| real_wer | float | Yes | Original recording WER (from first available model) |
| real_cer | float | Yes | Original recording CER (from first available model) |
| models | object | No | Dict keyed by TTS model name → ModelResult |

**Identity**: `id` — one entry per prompt.

---

### ModelResult (nested within ModelComparisonEntry.models)

Per-model metrics within a model comparison entry.

| Field | Type | Nullable | Description |
|-------|------|----------|-------------|
| audio_path | string | Yes | Path to synthetic audio file |
| synth_wer | float | Yes | Synthetic WER |
| synth_cer | float | Yes | Synthetic CER |
| wer_degradation | float | Yes | WER degradation |
| cer_degradation | float | Yes | CER degradation |
| duration | float | Yes | Duration in seconds |
| silence_ratio | float | Yes | Silence ratio |
| mos | float | Yes | MOS score |
| mcd | float | Yes | MCD value |
| accepted | boolean | Yes | Acceptance status |

Empty object `{}` when the model has no quality.jsonl entry for this prompt.

---

### PerModelComparisonRow (output — to `training_dataset/tables/per_model_comparison.csv`)

| Field | Type | Description |
|-------|------|-------------|
| Model | string | TTS model name |
| Num_Samples | int | Total quality.jsonl entries for this model |
| Mean_Real_WER | float | Average real_wer across samples |
| Mean_Synth_WER | float | Average synth_wer across samples |
| Mean_WER_Degradation | float | Average wer_degradation (non-null only) |
| Mean_Duration_Diff | float | Average absolute difference between synth and original duration |
| Mean_Silence_Ratio | float | Average silence_ratio |
| Acceptance_Rate | float | Percentage of accepted samples (0–100) |
| Mean_MOS | float | Average MOS (non-null only) |
| Mean_MCD | float | Average MCD (non-null only) |

---

### BestSelectionStatsRow (output — to `training_dataset/tables/best_selection_stats.csv`)

| Field | Type | Description |
|-------|------|-------------|
| Best_Model | string | TTS model name |
| Num_Selected | int | How many times this model was selected as best |
| Mean_WER_Degradation | float | Average WER degradation of selected samples |
| Mean_MOS | float | Average MOS of selected samples |
| Mean_MCD | float | Average MCD of selected samples |
| Selection_Reason_Breakdown | string | JSON mapping selection_reason → count |

---

### DatasetInfo (output — to `training_dataset/dataset_info.json`)

| Field | Type | Description |
|-------|------|-------------|
| best_selection.count | int | Number of entries in best_selection.jsonl |
| best_selection.total_duration_sec | float | Total duration of all best-selected audio |
| best_selection.mean_duration_sec | float | Mean duration of best-selected audio |
| best_selection.models_used | object | Model name → count of times selected |
| best_selection.selection_reasons | object | Selection reason → count |
| model_comparison.count | int | Number of entries in model_comparison.jsonl |
| model_comparison.total_prompts | int | Total unique prompts |
| model_comparison.acceptance_rate_by_model | object | Model name → acceptance rate (0–1) |
| generated_at | string | ISO 8601 timestamp of generation |

---

### TrainingManifestEntry (output — optional, to `training_dataset/training_manifest.jsonl`)

Simplified entry for immediate training consumption.

| Field | Type | Nullable | Description |
|-------|------|----------|-------------|
| id | string | No | Prompt identifier |
| text | string | No | Egyptian Arabic text |
| audio_path | string | No | Path to best synthetic audio file |

---

## Relationships

```
PromptEntry (1) ──── (N) QualityEntry        [one prompt, many model outputs]
QualityEntry (N) ──── (1) BestSelectionEntry  [many evaluated, one selected per prompt]
QualityEntry (N) ──── (1) ModelComparisonEntry [all models grouped per prompt]
BestSelectionEntry (1) ──── (1) TrainingManifestEntry [simplified projection]
```

## Validation Rules

- `best_model` in BestSelectionEntry MUST be one of the TTS model names from config
- `selection_reason` MUST be one of the 6 defined enum values
- Every prompt ID in quality.jsonl MUST appear in best_selection.jsonl exactly once
- Every TTS model name in config MUST appear as a key in ModelComparisonEntry.models
- `Acceptance_Rate` MUST be in range [0, 100]
- `Num_Selected` per model in BestSelectionStatsRow MUST sum to total entries in best_selection.jsonl
