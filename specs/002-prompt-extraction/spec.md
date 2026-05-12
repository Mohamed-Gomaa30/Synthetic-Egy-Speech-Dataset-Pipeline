# Feature Specification: Phase 1 — Prompt Extraction

**Feature Branch**: `002-prompt-extraction`
**Created**: 2026-05-12
**Status**: Draft
**Input**: PLAN.md Phase 1 section (Prompt Extraction)
**Depends on**: Phase 0 — Configuration & Environment (`config.yaml`)

## Overview

Loads the curated Egyptian Arabic dataset from Hugging Face, extracts audio to local files, applies light normalisation, and produces `data/prompts.jsonl` — the authoritative prompt list consumed by all downstream phases.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Extract Prompts from Hugging Face Dataset (Priority: P1)

A pipeline operator wants to load the Egyptian Arabic speech–text dataset from Hugging Face, extract the original human audio recordings to local files, and produce a structured prompt file so that downstream TTS and quality phases know exactly which texts to synthesise and which real recordings to compare against.

**Why this priority**: Without `prompts.jsonl`, no other pipeline phase can function. Phase 2 (TTS Synthesis) reads it to know which texts to synthesise. Phase 3 (Quality Assessment) uses `original_audio_path` to compute the real-audio baseline WER.

**Independent Test**: Can be fully tested by loading the configured HF dataset with a small `sample_limit`, verifying `prompts.jsonl` contains the expected number of entries with correct fields, and verifying audio files exist in `audio/originals/`.

**Acceptance Scenarios**:

1. **Given** the configuration specifies a valid HF dataset identifier and split, **When** the prompt extraction phase runs, **Then** the dataset is loaded and `data/prompts.jsonl` is produced with one entry per row containing `id`, `text`, and `original_audio_path`
2. **Given** the configuration specifies `sample_limit: 10`, **When** the prompt extraction phase runs, **Then** exactly 10 prompts are written to `prompts.jsonl` (the first 10 rows from the dataset)
3. **Given** the HF dataset has audio bytes in the configured audio column, **When** the prompt extraction phase runs, **Then** each audio entry is extracted as a WAV file to `audio/originals/` and the local file path is stored as `original_audio_path`
4. **Given** the prompt extraction phase has already produced `prompts.jsonl`, **When** the phase is re-run, **Then** already-processed entries are skipped (resumability) and only new entries are appended

---

### User Story 2 - Normalise Egyptian Arabic Text (Priority: P2)

A pipeline operator wants the extracted text prompts to undergo light normalisation (diacritic removal, whitespace collapse) while preserving authentic spelling variations so that the downstream TTS engines receive clean but dialect-faithful input.

**Why this priority**: Normalisation ensures TTS engines receive clean input without distortions. However, it must preserve dialectal spelling diversity (e.g., إيه vs ايه, أ/إ/ا variants) so the STT trains on real-world variation. Alef unification is explicitly deferred to Phase 3 WER computation.

**Independent Test**: Can be tested by providing texts with diacritics, extra whitespace, and alef variants, then verifying that diacritics are stripped, whitespace is collapsed, but alef variants remain intact.

**Acceptance Scenarios**:

1. **Given** a text containing Arabic diacritics (tashkeel), **When** normalisation is applied, **Then** all diacritics are removed but the base letters remain
2. **Given** a text with multiple consecutive spaces or leading/trailing whitespace, **When** normalisation is applied, **Then** the text contains only single spaces with no leading/trailing whitespace
3. **Given** a text with alef variants (أ, إ, ا), **When** normalisation is applied, **Then** the alef variants are preserved as-is (not unified) — alef unification happens only in Phase 3 WER computation

---

### User Story 3 - Filter Invalid Text Entries (Priority: P3)

A pipeline operator wants the pipeline to automatically skip any rows that lack meaningful Arabic text content so that TTS engines never receive garbage or empty input.

**Why this priority**: This is a safety net. The source dataset (Egyptian-Speech-Audio-Text-1k, ~1000 rows) is expected to have no empty fields, but the filter ensures robustness against unexpected data quality issues.

**Independent Test**: Can be tested by injecting rows with no Arabic words and verifying they are excluded from `prompts.jsonl`.

**Acceptance Scenarios**:

1. **Given** a dataset row with no Arabic words (fewer than 2 Arabic letters), **When** the prompt extraction phase processes it, **Then** the row is excluded from `prompts.jsonl`
2. **Given** a dataset row with at least one Arabic word (≥2 Arabic letters), **When** the prompt extraction phase processes it, **Then** the row is included in `prompts.jsonl`

---

### User Story 4 - Resumable Prompt Extraction (Priority: P4)

A pipeline operator wants prompt extraction to be resumable so that if the process is interrupted (e.g., network failure during download, disk full during audio extraction), re-running picks up where it left off without re-processing already-completed rows.

**Why this priority**: Resumability is a core pipeline principle (Constitution IV). For a ~1000-row dataset it may seem unnecessary, but audio extraction and HF download can fail, and the pattern must be established early.

**Independent Test**: Can be tested by running extraction on a subset, interrupting, then re-running and verifying only the remaining rows are processed.

**Acceptance Scenarios**:

1. **Given** `prompts.jsonl` already contains 500 entries, **When** the prompt extraction phase is re-run, **Then** only rows not already in `prompts.jsonl` are processed and appended
2. **Given** `sample_limit: 100` and 60 entries already in `prompts.jsonl`, **When** the phase is re-run, **Then** only the remaining 40 rows within the 100-row cap are processed

---

### Edge Cases

- What happens if the HF dataset identifier is valid but the specified split does not exist?
- What happens if the configured `text_column` or `audio_column` does not exist in the dataset?
- What happens if an audio entry in the HF dataset is empty or corrupted?
- What happens if `sample_limit` is set to `null` (process all ~1000 rows)?
- What happens if duplicate texts exist in the dataset? (Allowed — grouped by text hash later in Phase 3)
- What happens if the `audio/originals/` directory already contains files from a previous run? (Skip extraction for existing files)
- What happens if the HF download fails due to network issues or authentication?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST load the source dataset from Hugging Face using the dataset identifier, split, and column names specified in `config.yaml`
- **FR-002**: The system MUST respect the `sample_limit` configuration value: when set, load only the first N rows from the dataset; when null, load all rows
- **FR-003**: The system MUST assign each prompt a unique sequential identifier in the format `egy_` + zero-padded row index (e.g., `egy_0001`, `egy_0002`)
- **FR-004**: The system MUST extract audio from the configured audio column of the HF dataset and save each as a WAV file in `audio/originals/` with the filename `{id}.wav`
- **FR-005**: The system MUST store the local file path of the extracted audio as `original_audio_path` in the prompt entry
- **FR-006**: The system MUST apply the following normalisation to the text column: (1) strip Arabic diacritics (tashkeel), (2) collapse multiple consecutive spaces to a single space, (3) strip leading and trailing whitespace
- **FR-007**: The system MUST preserve Arabic spelling variations including alef variants (أ, إ, ا) in the extracted text — alef unification is NOT applied at this stage
- **FR-008**: The system MUST filter out any row where the normalised text contains fewer than 2 Arabic letters (Unicode Arabic block U+0600–U+06FF)
- **FR-009**: The system MUST write one JSON line per valid prompt to `data/prompts.jsonl` with fields: `id` (string), `text` (string), `original_audio_path` (string)
- **FR-010**: The system MUST support resumability: on re-run, rows whose `id` already appears in `prompts.jsonl` are skipped
- **FR-011**: The system MUST skip audio extraction for files that already exist in `audio/originals/`
- **FR-012**: The system MUST read all configuration values (dataset ID, split, sample_limit, column names) from `config.yaml` via the `PipelineConfig` object — no hard-coded values

### Key Entities

- **Prompt Entry**: A single row in `data/prompts.jsonl` containing a unique ID, the normalised Egyptian Arabic text, and the local path to the extracted original audio file. This is the atomic unit consumed by Phase 2 (TTS) and Phase 3 (Quality Assessment).
- **Original Audio File**: A WAV file extracted from the Hugging Face dataset's audio column, saved to `audio/originals/{id}.wav`. Used by Phase 3 as the ground-truth reference for WER degradation and MCD computation.
- **Prompts JSONL**: The authoritative prompt list (`data/prompts.jsonl`). Line-delimited JSON, one object per prompt. Append-only for resumability. Consumed by Phase 2 and Phase 3.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: `data/prompts.jsonl` contains exactly the expected number of entries (after filtering) matching the `sample_limit` or total dataset size
- **SC-002**: Every entry in `prompts.jsonl` has all three required fields (`id`, `text`, `original_audio_path`) with non-empty values
- **SC-003**: Every `original_audio_path` in `prompts.jsonl` points to an existing WAV file in `audio/originals/`
- **SC-004**: No diacritics (tashkeel) remain in any text entry; no double spaces or leading/trailing whitespace
- **SC-005**: Alef variants (أ, إ, ا) are preserved as-is in the extracted text
- **SC-006**: Re-running the phase when `prompts.jsonl` already exists does not duplicate any entries (resumability)
- **SC-007**: Phase reads all parameters from `PipelineConfig` with zero hard-coded dataset identifiers, column names, or limits

## Assumptions

- The source dataset (`MohamedGomaa30/Egyptian-Speech-Audio-Text-1k`) contains ~1000 rows with no empty fields in the text or audio columns
- The HF dataset audio column contains embedded audio bytes (not file paths), which must be extracted to local WAV files
- The dataset is publicly accessible or the `hf_token` in `config.yaml` provides the necessary authentication
- The `text_column` and `audio_column` names in `config.yaml` match the actual column names in the HF dataset
- Duplicate texts in the dataset are allowed and preserved; they are grouped by text hash in Phase 3
- Changing the configuration while the pipeline is running is not supported; the operator must restart for changes to take effect

## Clarifications

### Session 2026-05-12

- Q: How should prompt IDs be generated? → A: Sequential with prefix `egy_` + zero-padded row index (e.g., `egy_0001`), based on HF dataset row order
- Q: Should alef variants (أ/إ/ا) be unified in Phase 1 or left for Phase 3? → A: Leave alef variants as-is in Phase 1; unify only in Phase 3 WER computation (matches PLAN.md design)
- Q: How should audio bytes from the HF dataset be handled? → A: Extract audio bytes to local WAV files in `audio/originals/`, store the local path as `original_audio_path`
- Q: What minimum Arabic content should a text have to pass filtering? → A: At least one Arabic word (≥2 Arabic letters from Unicode Arabic block). The dataset has no empty fields, so this is a safety net.
- Q: When `sample_limit` is set and resumption triggers, does the limit cap total rows or new rows per run? → A: `sample_limit` caps total rows loaded from HF (e.g., limit=100 → first 100 rows; resume skips already-done within those 100). Dataset is ~1000 rows.
