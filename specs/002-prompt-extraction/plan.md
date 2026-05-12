# Implementation Plan: Phase 1 — Prompt Extraction

**Branch**: `002-prompt-extraction` | **Date**: 2026-05-12 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/002-prompt-extraction/spec.md`
**Depends on**: Phase 0 — Configuration & Environment (completed, `src/config/` available)

## Summary

Load the curated Egyptian Arabic speech–text dataset from Hugging Face, extract original human audio recordings to local WAV files, apply light text normalisation (strip diacritics, collapse whitespace, preserve spelling variations), filter rows lacking meaningful Arabic content, and produce `data/prompts.jsonl` — the authoritative prompt list consumed by all downstream phases (TTS synthesis and quality assessment). Support resumability by skipping already-processed entries on re-run.

## Technical Context

**Language/Version**: Python 3.11
**Primary Dependencies**: Hugging Face `datasets` (dataset loading), `PipelineConfig` from `src/config/` (Phase 0), `json` (JSONL output), `re` (text normalisation), `soundfile`/`scipy.io.wavfile` (audio extraction)
**Storage**: File-based — `data/prompts.jsonl` (append-only JSONL), `audio/originals/` (WAV files)
**Testing**: pytest with unit tests (normalisation, filtering) and integration tests (HF dataset load + audio extraction)
**Target Platform**: Linux server with NVIDIA T4 16GB GPU (though this phase is CPU-only)
**Project Type**: CLI pipeline (data processing stage)
**Performance Goals**: Load + extract ~1000 rows in under 60 seconds; audio extraction is I/O-bound, not compute-bound
**Constraints**: All parameters from `PipelineConfig` — zero hard-coded values; resumable; append-only JSONL
**Scale/Scope**: ~1000 rows from `MohamedGomaa30/Egyptian-Speech-Audio-Text-1k`; 3 fields per prompt entry

## Constitution Check

*GATE: Must pass before Phase 1 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Configuration-First | **PASS** | All parameters (dataset_id, split, sample_limit, column names) read from `PipelineConfig`. No hard-coded HF identifiers or column names. |
| II. Quality-First (NON-NEGOTIABLE) | **PASS** | Text filtering (≥2 Arabic letters) ensures TTS never receives garbage input. Normalisation (diacritic removal, whitespace collapse) ensures clean TTS input. Both support downstream quality. |
| III. Egyptian Dialect Fidelity | **PASS** | Real Egyptian Arabic corpus loaded from HF. Spelling variations (alef variants أ/إ/ا) preserved in Phase 1. Alef unification deferred to Phase 3 WER computation per PLAN.md. |
| IV. Resumability & Reliability | **PASS** | Append-only JSONL with ID-based skip logic. Audio extraction skips existing files. `sample_limit` caps total rows; resume skips already-done within cap. |
| V. Transparency & Traceability | **PASS** | Each prompt entry has unique `id`, original `text`, and `original_audio_path` — full provenance for downstream tracing. |
| GPU Optimization Standards | **PASS** | This phase is CPU-only (dataset loading + file I/O). No GPU operations. |
| Data Quality Requirements | **PASS** | Text filter ensures minimum Arabic content. Normalisation ensures clean input. These are pre-conditions for downstream quality gates. |
| Development Workflow | **PASS** | Sequential processing of dataset rows. No model loading in this phase. |
| Quality Gates | **PASS** | Invalid config (missing columns, bad dataset ID) caught at startup via Phase 0 validator. Missing audio entries logged and handled gracefully. |

**Gate Result**: ALL PASS — proceed to Phase 0 research.

## Project Structure

### Documentation (this feature)

```text
specs/002-prompt-extraction/
├── plan.md           # This file
├── spec.md           # Feature specification
├── research.md       # Phase 0 output
├── data-model.md     # Phase 1 output
├── quickstart.md     # Phase 1 output
├── contracts/        # Phase 1 output
│   └── prompts-schema.md
└── checklists/       # Phase 2 output
```

### Source Code (repository root)

```text
src/
├── config/           # Phase 0 (already exists)
├── extraction/       # Phase 1 new module
│   ├── __init__.py
│   ├── loader.py     # HF dataset loading
│   ├── normalise.py  # Text normalisation (diacritics, whitespace)
│   ├── filter.py     # Arabic content filter
│   └── writer.py     # JSONL writer with resumability
tests/
├── unit/
│   ├── test_normalise.py
│   ├── test_filter.py
│   └── test_writer.py
└── integration/
    └── test_extraction.py
```

**Structure Decision**: New `src/extraction/` module. Follows the single-project pattern established in Phase 0. The extraction module is a self-contained stage that reads `PipelineConfig` and produces `data/prompts.jsonl` + `audio/originals/`.

## Constitution Re-Check (Post-Design)

*GATE: Re-evaluate after Phase 1 design is complete.*

| Principle | Status | Post-Design Evidence |
|-----------|--------|----------------------|
| I. Configuration-First | **PASS** | All dataset parameters from `PipelineConfig.source` (dataset_id, split, sample_limit, text_column, audio_column). Audio output directory derived from project structure, not config. |
| II. Quality-First | **PASS** | `filter.py` enforces minimum Arabic content. `normalise.py` strips diacritics and collapses whitespace — clean input for TTS. |
| III. Egyptian Dialect Fidelity | **PASS** | `normalise.py` explicitly preserves alef variants. Real Egyptian HF dataset is the source. Code-switching preserved as-is. |
| IV. Resumability & Reliability | **PASS** | `writer.py` checks existing `prompts.jsonl` for processed IDs. `loader.py` skips audio files already on disk. Append-only writes. |
| V. Transparency & Traceability | **PASS** | Each prompt entry carries `id` + `text` + `original_audio_path` — complete provenance for Phase 2 and Phase 3. |
| GPU Optimization Standards | **PASS** | No GPU usage in this phase. |
| Data Quality Requirements | **PASS** | Text filter + normalisation are quality pre-conditions for downstream acceptance logic. |
| Development Workflow | **PASS** | No model loading. Sequential row processing. |
| Quality Gates | **PASS** | Invalid rows filtered out. Missing audio handled gracefully (logged, row excluded). |

**Post-Design Gate Result**: ALL PASS — design is constitution-compliant.

## Complexity Tracking

No constitution violations to justify.
