# Feature Specification: Phase 4 — Training-Ready Export

**Feature Branch**: `004-training-export`
**Created**: 2026-05-12
**Status**: Draft
**Input**: PLAN.md Phase 4 section (Training-Ready Export)
**Depends on**: Phase 2+3 — TTS Synthesis & Quality Assessment (`data/quality.jsonl`, `data/manifest.jsonl`, `audio/`)

## Overview

Assembles the final training-ready dataset from Phase 2+3 outputs. For each prompt, selects the single best synthetic audio across all TTS models (primary deliverable) and produces a full model-comparison manifest (secondary deliverable). Generates comparison tables, aggregate statistics, and organises everything for direct upload as a Hugging Face dataset repository.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Select Best Synthetic Sample per Prompt (Priority: P1)

A pipeline operator wants the system to automatically pick the highest-quality synthetic audio for each prompt across all TTS models, so that the resulting training dataset contains exactly one clean sample per prompt with no duplicates or low-quality entries.

**Why this priority**: This is the core value proposition of Phase 4 — producing a training-ready dataset. Without best-selection, the downstream STT model would either receive redundant samples (one per model per prompt) or require manual curation, defeating the pipeline's automation goal.

**Independent Test**: Can be fully tested by providing `quality.jsonl` with entries for 3 prompts across 2 TTS models (including both accepted and rejected samples), running the best-selection logic, and verifying that each prompt has exactly one entry in `best_selection.jsonl` with the correct model selected based on the priority rules.

**Acceptance Scenarios**:

1. **Given** `quality.jsonl` contains entries for a prompt from 3 accepted TTS models with `wer_degradation` values of 0.10, 0.05, and 0.15, **When** best selection runs, **Then** the model with `wer_degradation = 0.05` is selected as the best and recorded in `best_selection.jsonl` with `selection_reason: "lowest_wer_degradation"`
2. **Given** two accepted models for the same prompt have identical `wer_degradation`, **When** best selection runs, **Then** the model with the higher `mos` score is selected, and `selection_reason` reflects the MOS tiebreaker
3. **Given** all TTS model samples for a prompt are rejected (`accepted: false`), **When** best selection runs, **Then** the model with the lowest `synth_wer` is selected and `selection_reason` reflects the fallback
4. **Given** only one TTS model produced an accepted sample for a prompt, **When** best selection runs, **Then** that model is selected as the best

---

### User Story 2 - Build Full Model Comparison Dataset (Priority: P2)

A pipeline operator wants a side-by-side comparison of all TTS models' performance on each prompt so that they can analyse model strengths, weaknesses, and acceptance patterns without re-processing raw quality data.

**Why this priority**: Model comparison is essential for understanding which TTS engines excel on Egyptian Arabic, which types of sentences are problematic, and how acceptance rates differ. It supports post-hoc analysis and informs future model selection.

**Independent Test**: Can be tested by providing `quality.jsonl` with entries for multiple prompts and models, running the export phase, and verifying that `model_comparison.jsonl` contains one entry per prompt with all models' metrics and acceptance status present.

**Acceptance Scenarios**:

1. **Given** `quality.jsonl` contains entries for 3 prompts across 4 TTS models, **When** model comparison export runs, **Then** `model_comparison.jsonl` contains exactly 3 entries, each with a `models` object containing all 4 model names as keys
2. **Given** a TTS model has no entry in `quality.jsonl` for a particular prompt (synthesis failed), **When** model comparison is built, **Then** that model's key in the `models` object is present but empty
3. **Given** a TTS model's sample was rejected, **When** model comparison is built, **Then** the rejected model's metrics are still included with `accepted: false`

---

### User Story 3 - Generate Comparison Tables and Statistics (Priority: P3)

A pipeline operator wants automatically generated CSV tables summarising per-model performance and best-selection statistics so that they can quickly review overall results without parsing JSONL files.

**Why this priority**: Comparison tables make pipeline results immediately accessible for reports, presentations, and quick model evaluation. They are derived data — important for usability but not blocking for the training dataset itself.

**Independent Test**: Can be tested by running the export phase on known `quality.jsonl` data and verifying that `per_model_comparison.csv` and `best_selection_stats.csv` contain the correct aggregated values (mean WER, acceptance rates, selection counts).

**Acceptance Scenarios**:

1. **Given** 4 TTS models produced accepted and rejected samples, **When** comparison tables are generated, **Then** `per_model_comparison.csv` contains one row per model with columns: Num_Samples, Mean_Real_WER, Mean_Synth_WER, Mean_WER_Degradation, Mean_Duration_Diff, Mean_Silence_Ratio, Acceptance_Rate, Mean_MOS, Mean_MCD
2. **Given** best selection distributed samples across models, **When** `best_selection_stats.csv` is generated, **Then** it contains one row per model that was selected at least once, with Num_Selected, Mean_WER_Degradation, Mean_MOS, Mean_MCD, and Selection_Reason_Breakdown
3. **Given** a model was never selected as best, **When** `best_selection_stats.csv` is generated, **Then** that model is either absent or shown with Num_Selected = 0

---

### User Story 4 - Produce Aggregate Dataset Information (Priority: P4)

A pipeline operator wants a summary file with aggregate counts, durations, and key statistics for both the best-selection and model-comparison datasets so that they can understand the dataset's scope and composition at a glance.

**Why this priority**: `dataset_info.json` provides a quick reference for dataset size and composition. Useful for documentation and HF dataset cards, but not required for the training data itself.

**Independent Test**: Can be tested by running the export phase and verifying `dataset_info.json` contains correct total counts, durations, and acceptance statistics.

**Acceptance Scenarios**:

1. **Given** best selection contains 800 entries and model comparison contains 1000 entries, **When** `dataset_info.json` is generated, **Then** it reports `best_selection_count: 800` and `model_comparison_count: 1000`
2. **Given** the total duration of all best-selected audio is 45 minutes, **When** `dataset_info.json` is generated, **Then** it reports the correct total and mean duration

---

### User Story 5 - Create Sample Subsets for Quick Review (Priority: P5)

A pipeline operator wants small curated subsets of audio-text pairs (best-selected and all-models) for quick manual review so that they can spot-check dataset quality without listening to the full corpus.

**Why this priority**: Sample subsets are a convenience feature for quality assurance. They are valuable but secondary to the primary training dataset output.

**Independent Test**: Can be tested by running the export phase and verifying that `samples/best_selected/` and `samples/all_models/` directories contain a configurable number of audio-text pairs with corresponding metadata.

**Acceptance Scenarios**:

1. **Given** the export phase runs with a sample size of 20, **When** sample subsets are created, **Then** `samples/best_selected/` contains 20 audio-text pairs and `samples/all_models/` contains 20 prompt groups (each with all models' audio)
2. **Given** the best selection contains fewer than 20 entries, **When** sample subsets are created, **Then** all available entries are included

---

### User Story 6 - Structure Output for Hugging Face Upload (Priority: P6)

A pipeline operator wants the `training_dataset/` directory to be structured so that it can be directly uploaded as a Hugging Face dataset repository with no further reorganisation.

**Why this priority**: HF-native output is a key pipeline principle (PLAN.md), but the actual upload is a separate action. This story ensures the directory layout is correct; the upload itself is out of scope.

**Independent Test**: Can be tested by verifying that `training_dataset/` contains all required files (`best_selection.jsonl`, `model_comparison.jsonl`, `tables/`, `dataset_info.json`, audio files) in the expected layout.

**Acceptance Scenarios**:

1. **Given** the export phase completes, **When** the operator inspects `training_dataset/`, **Then** it contains `best_selection.jsonl`, `model_comparison.jsonl`, `tables/per_model_comparison.csv`, `tables/best_selection_stats.csv`, `dataset_info.json`, and audio files organised by model and prompt ID
2. **Given** the export phase is re-run, **When** `training_dataset/` already exists, **Then** existing files are overwritten with updated data

---

### Edge Cases

- What happens if `quality.jsonl` is empty (no synthesis or evaluation completed)?
- What happens if a prompt has entries in `quality.jsonl` from only some of the configured TTS models?
- What happens if all models failed for a particular prompt (no entries at all in `quality.jsonl`)?
- What happens if `wer_degradation` is null for all models for a prompt (missing original audio)?
- What happens if `mos` is null for all samples being compared (MOS predictor unavailable)?
- What happens if `quality.jsonl` contains duplicate `(id, model)` entries?
- What happens if the configured TTS model names in `quality.jsonl` do not match the current `config.yaml` model list?
- What happens if `best_selection.jsonl` already exists from a previous export run?
- What happens if audio files referenced in `quality.jsonl` do not exist on disk?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST read all entries from `data/quality.jsonl` and group them by prompt ID to identify all available TTS model results per prompt
- **FR-002**: For each prompt, the system MUST select the best synthetic sample using the following priority: (1) lowest `wer_degradation` among accepted samples, (2) highest `mos` if degradation is equal, (3) lowest `synth_wer` if no samples are accepted
- **FR-003**: The system MUST write one entry per prompt to `training_dataset/best_selection.jsonl` with fields: `id`, `text`, `original_audio`, `real_wer`, `real_cer`, `best_model`, `best_audio`, `best_synth_wer`, `best_synth_cer`, `best_wer_degradation`, `best_cer_degradation`, `best_duration`, `best_silence_ratio`, `best_mos`, `best_mcd`, `selection_reason`
- **FR-004**: The system MUST populate the `selection_reason` field to indicate which selection criterion was applied: `"lowest_wer_degradation"`, `"highest_mos_tiebreak"`, or `"lowest_synth_wer_fallback"`
- **FR-005**: The system MUST write one entry per prompt to `training_dataset/model_comparison.jsonl` with a `models` object containing all configured TTS model names as keys, each with its full metrics and acceptance status from `quality.jsonl`
- **FR-006**: The system MUST include all TTS model names in the `models` object of `model_comparison.jsonl`, even if a model has no entry for that prompt (empty object)
- **FR-007**: The system MUST generate `training_dataset/tables/per_model_comparison.csv` with one row per TTS model containing: Num_Samples, Mean_Real_WER, Mean_Synth_WER, Mean_WER_Degradation, Mean_Duration_Diff, Mean_Silence_Ratio, Acceptance_Rate, Mean_MOS, Mean_MCD
- **FR-008**: The system MUST generate `training_dataset/tables/best_selection_stats.csv` with one row per model that appears in `best_selection.jsonl`, containing: Best_Model, Num_Selected, Mean_WER_Degradation, Mean_MOS, Mean_MCD, Selection_Reason_Breakdown
- **FR-009**: The system MUST generate `training_dataset/dataset_info.json` with aggregate counts, total durations, acceptance rates, and key statistics for both best-selection and model-comparison outputs
- **FR-010**: The system MUST create `training_dataset/samples/best_selected/` containing a configurable number of best-selected audio-text pairs for quick review
- **FR-011**: The system MUST create `training_dataset/samples/all_models/` containing a configurable number of prompt groups, each showing all models' audio for comparison
- **FR-012**: When `wer_degradation` is null for all models for a given prompt (e.g., missing original audio), the system MUST fall back to selecting the accepted sample with the lowest `synth_wer`; if no accepted samples exist, select the sample with the lowest `synth_wer` overall
- **FR-013**: When `mos` is null for samples being compared as tiebreakers, the system MUST skip the MOS tiebreaker and fall back to selecting the sample with the lowest `synth_cer`; if CER is also null, fall back to the first accepted sample alphabetically by model name
- **FR-014**: The system MUST skip prompts that have no entries at all in `quality.jsonl` and log a warning for each missing prompt
- **FR-015**: The system MUST handle duplicate `(id, model)` entries in `quality.jsonl` by using the last occurrence
- **FR-016**: The system MUST overwrite any existing files in `training_dataset/` when re-run, ensuring output always reflects the current `quality.jsonl`
- **FR-017**: The system MUST read the list of configured TTS model names from `config.yaml` via the `PipelineConfig` object to determine which models belong in `model_comparison.jsonl`
- **FR-018**: The system MUST read all configuration values (sample subset size, output directory, model names) from `config.yaml` via the `PipelineConfig` object — no hard-coded values
- **FR-019**: The system MUST include a `training_manifest.jsonl` (optional) containing one simplified entry per best-selected sample with fields: `id`, `text`, `audio_path` for immediate training use

### Key Entities

- **Best Selection Entry**: A single row in `training_dataset/best_selection.jsonl` representing the single best synthetic audio chosen for one prompt. Contains full metrics and the selection reason. This is the primary training data consumed by downstream STT fine-tuning.

- **Model Comparison Entry**: A single row in `training_dataset/model_comparison.jsonl` representing one prompt with all TTS models' results grouped together. Enables side-by-side model analysis and identifies which models excel on which sentence types.

- **Per-Model Comparison Table**: A CSV file (`training_dataset/tables/per_model_comparison.csv`) with one row per TTS model summarising its overall performance across all prompts. Used for quick model evaluation and reporting.

- **Best Selection Stats Table**: A CSV file (`training_dataset/tables/best_selection_stats.csv`) with one row per model showing how often it was selected as best and why. Reveals model specialisation patterns.

- **Dataset Info**: A JSON file (`training_dataset/dataset_info.json`) with aggregate statistics for the entire export. Provides a quick reference for dataset scope and composition.

- **Training Manifest**: An optional simplified JSONL file (`training_manifest.jsonl`) with one entry per best-selected sample containing only the fields needed for STT training: `id`, `text`, `audio_path`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every prompt ID present in `quality.jsonl` has exactly one entry in `best_selection.jsonl` with a valid `best_model` and `selection_reason`
- **SC-002**: Every entry in `best_selection.jsonl` contains all 16 required fields with non-null values for `id`, `text`, `best_model`, `best_audio`, `best_synth_wer`, `selection_reason`
- **SC-003**: `model_comparison.jsonl` contains one entry per prompt ID, and each entry's `models` object includes keys for all TTS models configured in `config.yaml`
- **SC-004**: Both CSV tables (`per_model_comparison.csv`, `best_selection_stats.csv`) are generated with correct aggregated values that match manual computation from `quality.jsonl`
- **SC-005**: `dataset_info.json` accurately reports total counts, durations, and acceptance rates for both best-selection and model-comparison datasets
- **SC-006**: Sample subsets (`samples/best_selected/`, `samples/all_models/`) contain the configured number of entries with valid audio-text pairs
- **SC-007**: The `training_dataset/` directory contains all required files in a layout suitable for direct Hugging Face dataset upload
- **SC-008**: Prompts with no `quality.jsonl` entries are skipped with a logged warning, and the export completes without error
- **SC-009**: Re-running the export phase overwrites previous output and produces consistent results from the same `quality.jsonl` input
- **SC-010**: All configuration values (model list, sample size, output paths) are read from `PipelineConfig` with zero hard-coded values

## Assumptions

- `data/quality.jsonl` exists and is a valid output from Phase 2+3; it contains entries for at least some `(prompt_id, model_name)` pairs
- The set of TTS model names configured in `config.yaml` matches the model names used in `quality.jsonl` entries
- Audio files referenced in `quality.jsonl` (`audio/{id}_{model}.wav`) exist on disk at the time of export
- `data/prompts.jsonl` exists and can be cross-referenced for text and original audio paths
- The pipeline operator will upload the `training_dataset/` directory to Hugging Face manually or via a separate script; this phase only ensures the directory structure is correct
- Null metric values (`mos`, `mcd`, `wer_degradation`) are expected for some entries and are handled by fallback logic in selection
- The export phase is a pure data-transformation step that requires no GPU and can run on CPU
- The number of prompts in `quality.jsonl` may be less than the number in `prompts.jsonl` if some syntheses failed
- Comparison tables use mean aggregation; median or other statistics are out of scope for this phase
- The sample subset size is configurable with a sensible default (e.g., 50 entries)
