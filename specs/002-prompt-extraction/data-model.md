# Data Model: Phase 1 — Prompt Extraction

**Feature**: 002-prompt-extraction
**Date**: 2026-05-12
**Source**: [spec.md](./spec.md) | [research.md](./research.md)

## Entity Relationship

```
PromptExtractor (1)
├── reads PipelineConfig (1) — from Phase 0
├── produces PromptEntry (*) — written to prompts.jsonl
└── produces OriginalAudioFile (*) — written to audio/originals/
```

## Entities

### PromptEntry

A single row in `data/prompts.jsonl`. The atomic unit consumed by Phase 2 (TTS Synthesis) and Phase 3 (Quality Assessment).

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| id | str | yes | — | Format: `egy_` + 4-digit zero-padded row index (e.g., `egy_0001`). Unique across all entries. |
| text | str | yes | — | Normalised Egyptian Arabic text. Diacritics stripped, whitespace collapsed, no leading/trailing spaces. Alef variants preserved. Must contain ≥2 Arabic letters (U+0600–U+06FF). Non-empty. |
| original_audio_path | str | yes | — | Local file path to extracted WAV file (e.g., `audio/originals/egy_0001.wav`). File must exist on disk after extraction. |

**Invariants**:
- `id` is deterministic: derived from the dataset row index (0-based → `egy_` + str(index + 1).zfill(4))
- `text` is the normalised version of the raw text from the HF dataset's `text_column`
- `original_audio_path` always follows the pattern `audio/originals/{id}.wav`

---

### OriginalAudioFile

A WAV file extracted from the Hugging Face dataset's audio column. Used by Phase 3 as the ground-truth reference for WER degradation and MCD computation.

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| path | str | yes | — | Local path: `audio/originals/{id}.wav` |
| sampling_rate | int | yes | — | From HF dataset audio column. Typically 16kHz. Must be > 0. |
| samples | numpy.ndarray | yes | — | Audio sample array from HF dataset. Written to WAV file via `soundfile.write()`. |

**Invariants**:
- Filename matches the prompt entry's `id`
- File is written only if it doesn't already exist (resumability)
- The sampling rate is preserved from the source dataset (no resampling in this phase)

---

### PromptExtractor

The main service class that orchestrates the extraction process. Reads config, loads dataset, processes rows, and writes output.

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| config | PipelineConfig | yes | — | Must be a validated PipelineConfig object from Phase 0. All dataset parameters read from `config.source`. |

**Behaviour**:
1. Load HF dataset using `config.source.dataset_id`, `config.source.split`, `config.source.sample_limit`
2. Validate column names (`config.source.text_column`, `config.source.audio_column`) exist in dataset
3. Read existing `prompts.jsonl` to get set of already-processed IDs
4. For each row in the dataset (within sample_limit):
   - Generate `id` from row index
   - If `id` already in processed set, skip
   - Extract text from `text_column`, normalise it
   - If normalised text has < 2 Arabic letters, skip
   - Extract audio from `audio_column` to `audio/originals/{id}.wav` (skip if file exists)
   - Append PromptEntry to `prompts.jsonl`
5. Return count of new entries written

**State transitions**:
- Not started → `prompts.jsonl` does not exist
- In progress → `prompts.jsonl` exists, may be partial
- Complete → `prompts.jsonl` contains entries for all valid rows within `sample_limit`

---

### NormalisationResult

Internal result of text normalisation. Not persisted directly — the `text` field is extracted and written to `prompts.jsonl`.

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| original | str | yes | — | Raw text from HF dataset |
| normalised | str | yes | — | Text after diacritic removal + whitespace collapse |
| arabic_letter_count | int | yes | — | Count of characters in U+0600–U+06FF range after normalisation. Used for filtering. |

**Invariants**:
- `normalised` has no diacritics (tashkeel), no double spaces, no leading/trailing whitespace
- `arabic_letter_count` is computed on `normalised` text

---

## Validation Rules Summary

### Per-Field Validation

| Rule | Level | Check | Message Template |
|------|-------|-------|------------------|
| VF-001 | error | Dataset ID does not exist or is inaccessible | "Failed to load dataset '{dataset_id}': {details}" |
| VF-002 | error | Split does not exist in dataset | "Split '{split}' not found in dataset '{dataset_id}'. Available splits: {splits}" |
| VF-003 | error | `text_column` not in dataset column names | "Column '{text_column}' not found in dataset. Available columns: {columns}" |
| VF-004 | error | `audio_column` not in dataset column names | "Column '{audio_column}' not found in dataset. Available columns: {columns}" |
| VF-005 | warning | Row filtered out (fewer than 2 Arabic letters) | "Row {index} (id={id}) filtered: text contains only {count} Arabic letter(s) (minimum: 2)" |
| VF-006 | warning | Audio entry is empty or corrupted | "Row {index} (id={id}): audio entry is empty or corrupted, skipping" |
