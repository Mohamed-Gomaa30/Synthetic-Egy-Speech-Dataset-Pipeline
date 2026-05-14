# Internal Module Contracts: Phase 4 — Training-Ready Export

This project is a CLI pipeline with no external API. The contracts below define the internal function interfaces between export sub-modules.

## selector.py — Best-Selection Logic

### `select_best(entries: list[dict], model_names: list[str]) -> dict`

Selects the single best quality entry from a list of model results for one prompt.

**Input**: `entries` — list of quality.jsonl entry dicts for the same prompt ID (one per model).
**Input**: `model_names` — list of all configured TTS model names (for reference).
**Output**: dict with keys `entry` (the selected QualityEntry dict), `selection_reason` (string enum).

**Selection priority**:
1. Among `accepted=true` entries: lowest `wer_degradation` (skip nulls)
2. Tiebreaker: highest `mos` → lowest `synth_cer` → alphabetical model name
3. Fallback (no accepted): lowest `synth_wer` among all entries

**Edge cases**:
- Empty `entries` → returns `None` (caller must handle)
- All `wer_degradation` null → fall to `synth_wer` comparison among accepted
- All entries rejected → use lowest `synth_wer` regardless of acceptance

---

## comparison.py — Model-Comparison Builder

### `build_comparison_entry(prompt: dict, entries_by_model: dict[str, dict], model_names: list[str]) -> dict`

Builds one model-comparison entry for a prompt.

**Input**: `prompt` — prompt dict with `id`, `text`, `original_audio_path`.
**Input**: `entries_by_model` — dict mapping model name → quality entry dict (may be incomplete).
**Input**: `model_names` — all configured model names.
**Output**: dict with `id`, `text`, `original_audio`, `real_wer`, `real_cer`, `models` (dict keyed by model name).

**Guarantees**:
- Every model in `model_names` appears as a key in `models`.
- Missing models have empty dict `{}` as value.
- `real_wer`/`real_cer` sourced from first non-null model entry.

---

## tables.py — CSV Table Generation

### `generate_per_model_comparison(quality_entries: list[dict]) -> list[dict]`

Aggregates quality entries by model into per-model statistics rows.

**Input**: flat list of all quality.jsonl entry dicts.
**Output**: list of row dicts with fields: `Model`, `Num_Samples`, `Mean_Real_WER`, `Mean_Synth_WER`, `Mean_WER_Degradation`, `Mean_Duration_Diff`, `Mean_Silence_Ratio`, `Acceptance_Rate`, `Mean_MOS`, `Mean_MCD`.

### `generate_best_selection_stats(best_entries: list[dict]) -> list[dict]`

Aggregates best-selection entries by `best_model`.

**Input**: list of best_selection.jsonl entry dicts.
**Output**: list of row dicts with fields: `Best_Model`, `Num_Selected`, `Mean_WER_Degradation`, `Mean_MOS`, `Mean_MCD`, `Selection_Reason_Breakdown`.

---

## dataset_info.py — Aggregate Statistics

### `generate_dataset_info(best_entries: list[dict], comparison_entries: list[dict], quality_entries: list[dict]) -> dict`

Produces the `dataset_info.json` content.

**Input**: best-selection entries, model-comparison entries, raw quality entries.
**Output**: dict matching DatasetInfo schema (counts, durations, model distribution, acceptance rates, timestamp).

---

## samples.py — Sample Subset Creation

### `create_sample_subsets(best_entries: list[dict], quality_by_prompt: dict, sample_size: int, output_dir: Path, audio_dir: Path) -> None`

Copies audio files and writes metadata for best_selected and all_models sample subsets.

**Input**: best-selection entries (ordered by ID), quality entries grouped by prompt, sample size, output directory, audio directory.
**Output**: Files on disk in `output_dir/samples/best_selected/` and `output_dir/samples/all_models/`.
**Side effects**: Creates directories, copies WAV files, writes metadata.

**Guarantees**:
- If `sample_size` > number of entries, all entries are used.
- Missing audio files are skipped with a warning (not an error).

---

## writer.py — Output File Writing

### `write_best_selection(entries: list[dict], output_dir: Path) -> None`
### `write_model_comparison(entries: list[dict], output_dir: Path) -> None`
### `write_training_manifest(best_entries: list[dict], output_dir: Path) -> None`
### `write_per_model_csv(rows: list[dict], output_dir: Path) -> None`
### `write_best_selection_csv(rows: list[dict], output_dir: Path) -> None`
### `write_dataset_info(info: dict, output_dir: Path) -> None`

Each function writes its respective output file to the `training_dataset/` directory. Creates subdirectories as needed. Overwrites existing files.

---

## runner.py — Export Orchestrator

### `run_export(config: PipelineConfig, data_dir: Path, audio_dir: Path) -> dict`

Main entry point. Orchestrates the full export pipeline.

**Input**: `config` (PipelineConfig with ExportConfig), `data_dir` (path to `data/`), `audio_dir` (path to `audio/`).
**Output**: summary dict with `total_prompts`, `total_best_selected`, `total_models`, `output_dir`, `elapsed_seconds`.

**Guarantees**:
- Creates `training_dataset/` directory with all output files.
- Returns summary even if quality.jsonl is empty (produces empty outputs).
- Logs warnings for missing prompts, duplicate entries, missing audio.
