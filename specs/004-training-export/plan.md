# Phase 4 Implementation Plan: Training-Ready Export

**Branch**: `004-training-export`
**Depends on**: Phase 2+3 (`data/quality.jsonl`, `data/manifest.jsonl`, `data/prompts.jsonl`, `audio/`)
**Spec**: `specs/004-training-export/spec.md`

---

## Architecture Overview

```
run_export(config)
├── load_quality_entries(data/quality.jsonl)     # FR-001, FR-015
├── load_prompts(data/prompts.jsonl)             # cross-reference text + original_audio
├── load_config_model_names(config.tts_models)   # FR-017
│
├── for each prompt_id, group entries by model:
│   ├── select_best(entries, config)             # FR-002, FR-004, FR-012, FR-013
│   │   ├── filter accepted samples
│   │   ├── primary: min wer_degradation (skip nulls)
│   │   ├── tiebreak: max mos (skip nulls → min synth_cer → alphabetical)
│   │   └── fallback: min synth_wer among all (if no accepted)
│   ├── build_best_selection_entry(...)          # FR-003
│   └── build_model_comparison_entry(...)        # FR-005, FR-006
│
├── write best_selection.jsonl                   # FR-003
├── write model_comparison.jsonl                 # FR-005
│
├── generate_per_model_comparison(quality_entries) → CSV  # FR-007
├── generate_best_selection_stats(best_entries) → CSV      # FR-008
├── generate_dataset_info(best_entries, comparison_entries) → JSON  # FR-009
│
├── create_sample_subsets(best_entries, comparison_entries, sample_size)  # FR-010, FR-011
│   ├── samples/best_selected/  (N audio-text pairs)
│   └── samples/all_models/     (N prompt groups)
│
├── write_training_manifest(best_entries)        # FR-019
└── log_summary()
```

---

## Technical Context

**Language/Version**: Python 3.11
**Primary Dependencies**: pydantic (config), pandas (CSV tables), json (stdlib), shutil (sample copy)
**Storage**: File-based (JSONL, CSV, JSON, WAV) — no database
**Testing**: pytest with mocked file I/O
**Target Platform**: CPU-only (no GPU needed for export)
**Project Type**: CLI pipeline (data transformation stage)
**Performance Goals**: Process ~4000 quality entries in under 10 seconds (pure CPU, no model inference)
**Constraints**: Must read quality.jsonl from Phase 2+3 output; must produce HF-compatible directory layout
**Scale/Scope**: ~1000 prompts × 4 TTS models = ~4000 quality entries; ~4000 audio files

---

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Configuration-First | ✅ PASS | All parameters (model names, sample size, output dir, thresholds) read from PipelineConfig via config.yaml. No hard-coded values. New `ExportConfig` section added to schema. |
| II. Quality-First | ✅ PASS | Best-selection logic uses quality metrics (WER degradation, MOS, synth_wer) from quality.jsonl. All quality fields preserved in both output files. |
| III. Egyptian Dialect Fidelity | ✅ PASS | No text or audio modification — only selection and reorganisation of existing Phase 2+3 outputs. Dialect fidelity inherited from earlier phases. |
| IV. Resumability & Reliability | ✅ PASS | Export phase is idempotent — re-run overwrites existing output (FR-016). No partial state; complete output produced atomically. |
| V. Transparency & Traceability | ✅ PASS | Full provenance: selection_reason in best_selection.jsonl, all models in model_comparison.jsonl, comparison tables with per-model stats. |

**Post-Phase 1 re-check**: All gates remain PASS. No violations introduced by design.

---

## Module Structure

```
src/
├── export/
│   ├── __init__.py           # Public API: run_export(config)
│   ├── selector.py           # Best-selection logic (lowest degradation → MOS tiebreak → synth_wer fallback)
│   ├── comparison.py         # Model-comparison entry builder (group by prompt, include all models)
│   ├── tables.py             # CSV table generation (per_model_comparison, best_selection_stats)
│   ├── dataset_info.py       # Aggregate statistics JSON (counts, durations, acceptance rates)
│   ├── samples.py            # Sample subset creation (copy audio + write metadata)
│   ├── writer.py             # Write best_selection.jsonl, model_comparison.jsonl, training_manifest.jsonl
│   └── runner.py             # Main export orchestrator — loads quality data, calls sub-modules, writes output
└── config/
    └── schema.py             # Extended with ExportConfig
```

---

## Key Implementation Decisions

### 1. ExportConfig Addition to PipelineConfig

Add a new config section for export parameters:

```python
class ExportConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')
    output_dir: str = Field(default="training_dataset")
    sample_size: int = Field(default=50, ge=1)
    include_training_manifest: bool = Field(default=True)
```

Update `PipelineConfig` with `export: ExportConfig = Field(default_factory=ExportConfig)`.
Update `config.example.yaml` with the new section.

### 2. Best-Selection Logic (selector.py)

Three-tier priority for selecting the best model per prompt:

1. **Among accepted samples**: Select the one with the lowest `wer_degradation`
   - Skip entries where `wer_degradation` is null (e.g., missing original audio)
   - If all accepted entries have null `wer_degradation`, select by lowest `synth_wer`
2. **Tiebreaker**: If two accepted samples have identical `wer_degradation`, select by highest `mos`
   - If `mos` is null for tied entries, fall back to lowest `synth_cer`
   - If CER is also null, fall back to alphabetical model name (deterministic)
3. **Fallback (no accepted samples)**: Select the sample with the lowest `synth_wer` overall
   - If `synth_wer` is null for all, select the first entry alphabetically by model name

The `selection_reason` field is populated as:
- `"lowest_wer_degradation"` — primary criterion applied
- `"highest_mos_tiebreak"` — MOS tiebreaker applied
- `"lowest_synth_cer_tiebreak"` — CER tiebreaker applied (null MOS)
- `"alphabetical_tiebreak"` — alphabetical tiebreaker applied (null MOS and CER)
- `"lowest_synth_wer_fallback"` — fallback (no accepted samples or all null degradation)
- `"lowest_synth_wer_null_degradation"` — accepted but all degradation null

### 3. Model-Comparison Entry Structure (comparison.py)

For each prompt, produce one entry with a `models` dict keyed by model name:

```python
{
    "id": "egy_0001",
    "text": "...",
    "original_audio": "audio/originals/egy_0001.wav",
    "real_wer": 0.05,
    "real_cer": 0.02,
    "models": {
        "chatterbox_egyptian": { ... full metrics ... },
        "lahgtna": { ... },
        "habibi": {},
        "egtts_v01": {}
    }
}
```

Models with no quality.jsonl entry get an empty dict. `real_wer`/`real_cer` are taken from the first available model entry (they are identical across models due to caching).

### 4. CSV Table Generation (tables.py)

Use `pandas` for aggregation — it is already an implicit dependency via `datasets` and `jiwer`.

**per_model_comparison.csv**: One row per TTS model.
- Group quality.jsonl entries by `model`, compute means.
- `Acceptance_Rate` = count(accepted=True) / count(entries) × 100.
- `Mean_Duration_Diff` = mean of |synth_duration - original_duration|. Original duration from manifest or compute from original audio.

**best_selection_stats.csv**: One row per model that appears as `best_model` in best_selection.jsonl.
- Group by `best_model`, compute means of best-selection metrics.
- `Selection_Reason_Breakdown` = JSON string mapping reason → count.

### 5. Dataset Info (dataset_info.py)

```json
{
    "best_selection": {
        "count": 800,
        "total_duration_sec": 2700.5,
        "mean_duration_sec": 3.38,
        "models_used": {"chatterbox_egyptian": 350, "lahgtna": 280, ...},
        "selection_reasons": {"lowest_wer_degradation": 600, "highest_mos_tiebreak": 50, ...}
    },
    "model_comparison": {
        "count": 1000,
        "total_prompts": 1000,
        "acceptance_rate_by_model": {"chatterbox_egyptian": 0.85, ...}
    },
    "generated_at": "2026-05-12T14:30:00Z"
}
```

### 6. Sample Subsets (samples.py)

- `samples/best_selected/`: Copy N best-selected WAV files + write a `metadata.jsonl` with id, text, best_model, best_audio.
- `samples/all_models/`: For N prompts, copy all models' WAV files into subdirectories `{id}/` + write `metadata.json` per prompt.
- `sample_size` from `ExportConfig` (default 50). If fewer entries than sample_size, use all.
- Select first N entries from best_selection.jsonl (deterministic, ordered by prompt ID).

### 7. Handling Duplicate (id, model) Entries

Use last-occurrence-wins: when building the grouped dict, later entries overwrite earlier ones. Log a warning if duplicates are detected.

### 8. Handling Missing Prompts

After grouping quality.jsonl entries by ID, cross-reference with prompts.jsonl. Any prompt ID in prompts.jsonl that has no quality entries is logged as a warning and skipped (FR-014).

---

## Config Schema Additions

### New: `ExportConfig`

```python
class ExportConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')
    output_dir: str = Field(default="training_dataset", min_length=1)
    sample_size: int = Field(default=50, ge=1)
    include_training_manifest: bool = Field(default=True)
```

### Updated: `PipelineConfig`

Add `export: ExportConfig = Field(default_factory=ExportConfig)`.
Update `config.example.yaml` accordingly.

---

## Dependencies to Add

```
pandas>=2.0    # CSV table generation (already implicit via datasets/jiwer)
```

No new GPU-dependent dependencies. Export is CPU-only.

---

## Data Flow

```
Input:
  data/quality.jsonl  → [{id, model, synth_wer, synth_cer, real_wer, real_cer,
                          wer_degradation, cer_degradation, real_transcription,
                          synth_transcription, duration, silence_ratio, mos, mcd, accepted}, ...]
  data/prompts.jsonl  → [{id, text, original_audio_path}, ...]
  data/manifest.jsonl → [{id, model, audio_path, duration, text, synthesis_time}, ...]
  audio/*.wav         → synthetic audio files
  config.yaml         → PipelineConfig (with new ExportConfig section)

Processing:
  1. Load quality.jsonl → group by id → deduplicate by (id, model)
  2. Load prompts.jsonl → build lookup {id: {text, original_audio_path}}
  3. For each prompt id in quality groups:
     a. Select best model (selector.py)
     b. Build best_selection entry
     c. Build model_comparison entry
  4. Generate CSV tables (tables.py)
  5. Generate dataset_info.json (dataset_info.py)
  6. Create sample subsets (samples.py)
  7. Write all output files (writer.py)

Output:
  training_dataset/
  ├── best_selection.jsonl        # Primary training dataset
  ├── model_comparison.jsonl      # Full model comparison
  ├── training_manifest.jsonl     # Simplified training manifest (optional)
  ├── dataset_info.json           # Aggregate statistics
  ├── tables/
  │   ├── per_model_comparison.csv
  │   └── best_selection_stats.csv
  ├── samples/
  │   ├── best_selected/          # N best-selected audio-text pairs
  │   │   ├── metadata.jsonl
  │   │   └── *.wav
  │   └── all_models/             # N prompt groups with all models
  │       ├── egy_0001/
  │       │   ├── metadata.json
  │       │   └── *.wav
  │       └── ...
  └── (audio files organized for HF upload)
```

---

## Error Handling Strategy

| Error | Action |
|-------|--------|
| `quality.jsonl` missing | ERROR — cannot proceed without evaluation data |
| `prompts.jsonl` missing | ERROR — cannot resolve text and original_audio for entries |
| `quality.jsonl` empty | WARN — produce empty output files, log that no data is available |
| `quality.jsonl` corrupted line | WARN — skip malformed lines, continue processing |
| Duplicate `(id, model)` entries | WARN — use last occurrence |
| Prompt in quality.jsonl but not in prompts.jsonl | WARN — use quality.jsonl data only, text may be missing |
| Audio file referenced but missing on disk | WARN in best_selection.jsonl (best_audio path still written), skip from sample subsets |
| `training_dataset/` already exists | Overwrite files (idempotent re-run) |
| `pandas` not installed | Fallback: write CSV manually using csv module |

---

## Testing Strategy

- **Unit tests**: Every module with mocked file I/O and in-memory quality data
- **Integration tests**: `runner.py` test with a small synthetic quality.jsonl (3 prompts × 2 models)
- **Edge case tests**: All null metric scenarios, no accepted samples, missing prompts, duplicate entries, empty quality.jsonl
- **All tests runnable without GPU** — export is CPU-only
- Target: >90% code coverage for `src/export/`

---

## Implementation Tasks (Ordered)

### Group A: Infrastructure & Config

| Task | Description | Depends |
|------|-------------|---------|
| T001 | Add `ExportConfig` to `schema.py`, update `PipelineConfig`, update `config.example.yaml` | - |
| T002 | Add `pandas>=2.0` to `requirements.txt` | - |
| T003 | Create `src/export/__init__.py` with public API stubs | - |
| T004 | Write tests for `ExportConfig` — validation, defaults, custom values | T001 |

### Group B: Core Selection Logic

| Task | Description | Depends |
|------|-------------|---------|
| T005 | Implement `src/export/selector.py` — best-selection logic with 3-tier priority + all null fallbacks | T001 |
| T006 | Write tests for `selector.py` — accepted samples (degradation, MOS tiebreak, CER tiebreak, alphabetical), all rejected, all null degradation, all null MOS, mixed nulls, single model, no entries | T005 |
| T007 | Implement `src/export/comparison.py` — model-comparison entry builder with all-models dict | T001 |
| T008 | Write tests for `comparison.py` — all models present, missing models (empty dict), real_wer from first available, duplicate (id, model) handling | T007 |

### Group C: Output Generation

| Task | Description | Depends |
|------|-------------|---------|
| T009 | Implement `src/export/writer.py` — write best_selection.jsonl, model_comparison.jsonl, training_manifest.jsonl | T005, T007 |
| T010 | Write tests for `writer.py` — output file format, field presence, overwrite on re-run | T009 |
| T011 | Implement `src/export/tables.py` — per_model_comparison.csv + best_selection_stats.csv via pandas (with csv fallback) | T005, T007 |
| T012 | Write tests for `tables.py` — correct aggregation, acceptance rate, selection_reason_breakdown, empty input | T011 |
| T013 | Implement `src/export/dataset_info.py` — aggregate counts, durations, acceptance rates, model distribution | T005, T007 |
| T014 | Write tests for `dataset_info.py` — correct totals, model counts, empty input | T013 |
| T015 | Implement `src/export/samples.py` — copy audio files + write metadata for best_selected and all_models subsets | T009 |
| T016 | Write tests for `samples.py` — correct number of samples, missing audio skip, sample_size > entries, metadata format | T015 |

### Group D: Orchestrator

| Task | Description | Depends |
|------|-------------|---------|
| T017 | Implement `src/export/runner.py` — main export orchestrator: load quality + prompts, call selector/comparison/tables/dataset_info/samples/writer | T005, T007, T009, T011, T013, T015 |
| T018 | Write tests for `runner.py` — mock sub-modules, verify full pipeline with 3 prompts × 2 models, verify output directory structure | T017 |

### Group E: End-to-End Validation

| Task | Description | Depends |
|------|-------------|---------|
| T019 | E2E test: small quality.jsonl (3 prompts × 2 models) + prompts.jsonl → verify all output files in `training_dataset/` | T017 |
| T020 | E2E test: re-run export → verify output is overwritten with same results (idempotent) | T019 |
| T021 | E2E test: all samples rejected → verify fallback selection in best_selection.jsonl | T019 |
| T022 | E2E test: missing audio files → verify best_selection paths written, samples subsets skip missing | T019 |
| T023 | E2E test: empty quality.jsonl → verify graceful handling with empty output | T019 |
