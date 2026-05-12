# Tasks: Phase 1 — Prompt Extraction

**Input**: Design documents from `/specs/002-prompt-extraction/`
**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/prompts-schema.md, quickstart.md

**Tests**: Not explicitly requested in the feature specification, but the plan.md specifies pytest with unit + integration tests. Test tasks are included.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3, US4)
- Include exact file paths in descriptions

## Path Conventions

- **Single project**: `src/`, `tests/` at repository root
- Source: `src/extraction/` (new module)
- Tests: `tests/unit/`, `tests/integration/`
- Output: `data/prompts.jsonl`, `audio/originals/`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Branch creation, dependency installation, and module scaffolding

- [x] T001 Create branch `002-prompt-extraction` from `001-config-environment` using `git checkout -b 002-prompt-extraction`
- [x] T002 Add `soundfile>=0.12` to `requirements.txt` (new dependency for WAV file writing — per research.md R2)
- [x] T003 Create empty `src/extraction/__init__.py` with module docstring: `"""Phase 1: Prompt Extraction — load HF dataset, normalise text, filter, write JSONL."""`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core data structures and output directory setup that ALL user stories depend on

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T004 [P] Create `NormalisationResult` frozen dataclass in `src/extraction/normalise.py` with fields: `original: str`, `normalised: str`, `arabic_letter_count: int` — per data-model.md entity NormalisationResult
- [x] T005 [P] Define output path constants in `src/extraction/writer.py`: `PROMPTS_JSONL_PATH = Path("data/prompts.jsonl")` and `AUDIO_DIR = Path("audio/originals")` — per contracts/prompts-schema.md File Contract
- [x] T006 [P] Implement `ensure_output_dirs()` in `src/extraction/writer.py` — creates `data/` and `audio/originals/` directories using `Path.mkdir(parents=True, exist_ok=True)` on both `PROMPTS_JSONL_PATH.parent` and `AUDIO_DIR`
- [x] T007 [P] Implement `generate_prompt_id(row_index: int) -> str` in `src/extraction/writer.py` — returns `f"egy_{str(row_index + 1).zfill(4)}"` per spec.md FR-003 and data-model.md PromptEntry.id invariant (0-based index → 1-based zero-padded to 4 digits)
- [x] T008 Implement `load_existing_ids(path: Path = PROMPTS_JSONL_PATH) -> set[str]` in `src/extraction/writer.py` — per research.md R5: if file doesn't exist return empty set; otherwise read line-by-line, parse JSON, collect `id` values into a set; skip empty lines and malformed JSON lines with `logger.warning`

**Checkpoint**: Foundation ready — output paths, IDs, and data structures defined. User story implementation can begin.

---

## Phase 3: User Story 2 — Normalise Egyptian Arabic Text (Priority: P2) 🎯 MVP

**Goal**: Light text normalisation (diacritic removal, whitespace collapse) that preserves alef variants and dialectal spelling — the most self-contained story, needed before filtering (US3) can run

**Independent Test**: Provide Arabic text with diacritics (tashkeel), extra whitespace, and alef variants (أ إ ا); verify diacritics stripped, whitespace collapsed, alef variants preserved

> **Why US2 before US3**: The filter (US3) counts Arabic letters in the *normalised* text. Normalisation must exist first. This is the only cross-story dependency.

### Unit Tests for User Story 2

- [x] T009 [P] [US2] Create `tests/unit/test_normalise.py`
- [x] T010 [P] [US2] Test `strip_diacritics` in `tests/unit/test_normalise.py`
- [x] T011 [P] [US2] Test alef variant preservation in `tests/unit/test_normalise.py`
- [x] T012 [P] [US2] Test `collapse_whitespace` in `tests/unit/test_normalise.py`
- [x] T013 [P] [US2] Test `count_arabic_letters` in `tests/unit/test_normalise.py`
- [x] T014 [P] [US2] Test `normalise` end-to-end in `tests/unit/test_normalise.py`

### Implementation for User Story 2

- [x] T015 [US2] Define compiled regex `_DIACRITICS_RE`
- [x] T016 [US2] Define compiled regex `_WHITESPACE_RE`
- [x] T017 [US2] Define compiled regex `_ARABIC_BLOCK_RE`
- [x] T018 [US2] Implement `strip_diacritics(text: str) -> str`
- [x] T019 [US2] Implement `collapse_whitespace(text: str) -> str`
- [x] T020 [US2] Implement `count_arabic_letters(text: str) -> int`
- [x] T021 [US2] Implement `normalise(text: str) -> NormalisationResult`

**Checkpoint**: Run `pytest tests/unit/test_normalise.py` — all tests should pass. Normalisation is fully functional and independently testable.

---

## Phase 4: User Story 3 — Filter Invalid Text Entries (Priority: P3)

**Goal**: Skip rows where normalised text has fewer than 2 Arabic letters (safety net per spec.md FR-008)

**Independent Test**: Provide NormalisationResult with 0, 1, 2, and 5 Arabic letters; verify 0 and 1 fail, 2 and 5 pass

### Unit Tests for User Story 3

- [x] T022 [P] [US3] Create `tests/unit/test_filter.py`
- [x] T023 [P] [US3] Test `passes_arabic_filter`
- [x] T024 [P] [US3] Test `MIN_ARABIC_LETTERS` constant
- [x] T025 [P] [US3] Test `filter_row`

### Implementation for User Story 3

- [x] T026 [US3] Define `MIN_ARABIC_LETTERS = 2` constant
- [x] T027 [US3] Import `NormalisationResult` from `src.extraction.normalise`
- [x] T028 [US3] Implement `passes_arabic_filter(arabic_letter_count: int, min_letters: int = MIN_ARABIC_LETTERS) -> bool`
- [x] T029 [US3] Implement `filter_row(normalisation_result: NormalisationResult, row_index: int) -> tuple[bool, str]`

**Checkpoint**: Run `pytest tests/unit/test_filter.py` — all tests should pass. Filtering is fully functional and independently testable.

---

## Phase 5: User Story 4 — Resumable Prompt Extraction (Priority: P4)

**Goal**: Append-only JSONL writing with ID-based skip logic and audio file existence checks — per spec.md FR-010, FR-011

**Independent Test**: Write entries to JSONL, then call write again — verify no duplicates. Write audio file, then call extract_audio — verify skip.

### Unit Tests for User Story 4

- [x] T030 [P] [US4] Create `tests/unit/test_writer.py`
- [x] T031 [P] [US4] Test `generate_prompt_id`
- [x] T032 [P] [US4] Test `load_existing_ids`
- [x] T033 [P] [US4] Test `write_prompt_entry`
- [x] T034 [P] [US4] Test `extract_audio`
- [x] T035 [P] [US4] Test `ensure_output_dirs`

### Implementation for User Story 4

- [x] T036 [US4] Add imports to `src/extraction/writer.py`
- [x] T037 [US4] Implement `write_prompt_entry(path: Path, entry: dict) -> None`
- [x] T038 [US4] Implement `extract_audio(audio_data: dict, output_path: Path) -> bool`

**Checkpoint**: Run `pytest tests/unit/test_writer.py` — all tests should pass. Resumable writing is fully functional and independently testable.

---

## Phase 6: User Story 1 — Extract Prompts from Hugging Face Dataset (Priority: P1)

**Goal**: The main orchestration — load HF dataset, apply normalisation + filtering + audio extraction, write `prompts.jsonl` — per spec.md FR-001 through FR-012

**Independent Test**: Mock `load_dataset` to return a small in-memory dataset with Arabic text and audio arrays, run `extract_prompts(config)`, verify `prompts.jsonl` has correct entries with all 3 fields, and audio files exist

> **Why US1 last**: US1 is the orchestration story that combines normalisation (US2), filtering (US3), and resumability (US4). Those must exist first.

### Integration Tests for User Story 1

- [x] T039 [P] [US1] Create `tests/integration/test_extraction.py`
- [x] T040 [P] [US1] Implement helper `_make_config`
- [x] T041 [P] [US1] Implement helper `_make_mock_dataset`
- [x] T042 [P] [US1] Implement helper `_arabic_row`
- [x] T043 [P] [US1] Test `load_source_dataset`
- [x] T044 [P] [US1] Test `validate_columns`
- [x] T045 [P] [US1] Test `extract_prompts` end-to-end
- [x] T046 [P] [US1] Test `extract_prompts` respects `sample_limit`
- [x] T047 [P] [US1] Test `extract_prompts` resumability
- [x] T048 [P] [US1] Test `extract_prompts` filters non-Arabic rows
- [x] T049 [P] [US1] Test entry field completeness
- [x] T050 [P] [US1] Test missing audio
- [x] T051 [P] [US1] Test return value

### Implementation for User Story 1

- [x] T052 [US1] Add imports to `src/extraction/loader.py`
- [x] T053 [US1] Implement `load_source_dataset(config: PipelineConfig) -> Dataset`
- [x] T054 [US1] Implement `validate_columns(dataset: Dataset, config: PipelineConfig) -> None`
- [x] T055 [US1] Implement `extract_prompts(config: PipelineConfig) -> int`
- [x] T056 [US1] Add `if __name__ == "__main__"` block to `src/extraction/loader.py`
- [x] T057 [US1] Update `src/extraction/__init__.py` to export the public API

**Checkpoint**: Run `pytest tests/integration/test_extraction.py` — all tests should pass. The full extraction pipeline is functional. Run `pytest tests/` — all 119 tests (49 Phase 0 + 70 Phase 1) should pass.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: End-to-end validation, configuration verification, and cleanup

- [x] T058 [P] Run `pytest tests/ -v` — ALL 119 tests pass
- [x] T059 [P] Verify no hard-coded dataset identifiers in `src/extraction/`
- [x] T060 [P] Run `python -m src.config.validator config.example.yaml` — no regressions
- [x] T061 Run `python -m src.extraction.loader` with `sample_limit: 5` — produces `data/prompts.jsonl` + `audio/originals/*.wav`
- [x] T062 Re-run — reports "Extracted 0 new prompts" (resumability verified)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion — BLOCKS all user stories
- **US2 — Normalisation (Phase 3)**: Depends on Phase 2 (needs NormalisationResult dataclass). No dependency on other user stories.
- **US3 — Filtering (Phase 4)**: Depends on Phase 2 AND US2 (imports NormalisationResult from normalise.py). **This is the only cross-story dependency.**
- **US4 — Resumable Writing (Phase 5)**: Depends on Phase 2 (needs path constants and generate_prompt_id). No dependency on US2 or US3.
- **US1 — Extract Prompts (Phase 6)**: Depends on ALL of US2, US3, US4 (orchestrates normalise → filter → write). Must be last.
- **Polish (Phase 7)**: Depends on all user stories being complete

### User Story Dependencies

- **US2 (P2)**: Can start after Phase 2. No dependencies on other stories. **Implement first.**
- **US3 (P3)**: Depends on US2 (imports NormalisationResult and uses normalise). **Implement second.**
- **US4 (P4)**: Can start after Phase 2. Independent of US2 and US3. **Can parallel with US3.**
- **US1 (P1)**: Depends on US2 + US3 + US4. **Implement last (orchestration layer).**

### Within Each User Story

- Tests written BEFORE implementation (TDD)
- Data structures before functions (e.g., NormalisationResult dataclass before normalise function)
- Helper functions before main functions (e.g., strip_diacritics before normalise)
- Story complete before moving to next

### Parallel Opportunities

- **Phase 1 Setup**: T002 (requirements.txt) and T003 (__init__.py) can run in parallel
- **Phase 2 Foundational**: T004, T005, T006, T007 can ALL run in parallel (different files or different functions in same file with no cross-dependencies)
- **Phase 3 US2 Tests**: T009–T014 can ALL run in parallel (same file but different test functions)
- **Phase 4 US3 vs Phase 5 US4**: These can run in parallel — US3 modifies `filter.py`, US4 modifies `writer.py`, no file conflicts
- **Phase 6 US1 Tests**: T039–T051 can ALL run in parallel (different test functions)
- **Phase 7 Polish**: T058, T059, T060 can run in parallel

---

## Parallel Example: Phase 2 Foundational

```bash
# All 4 foundational tasks in parallel (different concerns, no dependencies):
Task T004: "Create NormalisationResult dataclass in src/extraction/normalise.py"
Task T005: "Define output path constants in src/extraction/writer.py"
Task T006: "Implement ensure_output_dirs() in src/extraction/writer.py"
Task T007: "Implement generate_prompt_id() in src/extraction/writer.py"
```

## Parallel Example: US3 + US4 simultaneously

```bash
# These two stories can be implemented in parallel (different files):
# Developer A works on US3 (filter.py + test_filter.py):
Task T022: "Create tests/unit/test_filter.py"
Task T026: "Define MIN_ARABIC_LETTERS in src/extraction/filter.py"
Task T028: "Implement passes_arabic_filter() in src/extraction/filter.py"
Task T029: "Implement filter_row() in src/extraction/filter.py"

# Developer B works on US4 (writer.py + test_writer.py):
Task T030: "Create tests/unit/test_writer.py"
Task T036: "Add imports to src/extraction/writer.py"
Task T037: "Implement write_prompt_entry() in src/extraction/writer.py"
Task T038: "Implement extract_audio() in src/extraction/writer.py"
```

---

## Implementation Strategy

### MVP First (US2 Only)

1. Complete Phase 1: Setup (T001–T003)
2. Complete Phase 2: Foundational (T004–T008)
3. Complete Phase 3: US2 Normalisation (T009–T021)
4. **STOP and VALIDATE**: Run `pytest tests/unit/test_normalise.py` — all tests pass
5. Normalisation is independently functional — can demo diacritic removal, whitespace collapse, alef preservation

### Incremental Delivery

1. Setup + Foundational → Foundation ready
2. Add US2 (Normalisation) → Test independently → Diacritics stripped, whitespace clean
3. Add US3 (Filtering) → Test independently → Non-Arabic rows excluded
4. Add US4 (Resumable Writing) → Test independently → Append-only, skip existing
5. Add US1 (Full Pipeline) → Test end-to-end → `prompts.jsonl` + audio files produced
6. Add Polish → Full validation

### Key Implementation Notes for LLM Agents

- **No hard-coded values**: All dataset IDs, column names, and limits come from `PipelineConfig` (spec.md FR-012). The ONLY hard-coded strings are: JSON output keys (`"id"`, `"text"`, `"original_audio_path"`) and the output path pattern (`"audio/originals/"`)
- **Alef variants MUST be preserved**: The regex `[\u064B-\u065F\u0670]` removes tashkeel but does NOT touch أ (U+0623), إ (U+0625), or ا (U+0627). Do NOT use `camel_tools` or `pyarabic` — they unify alef variants (research.md R3)
- **`count_arabic_letters` includes diacritics**: The Arabic block U+0600–U+06FF includes diacritics. Always call `count_arabic_letters` AFTER `strip_diacritics` to get true letter count
- **HF audio format**: The HF `datasets` library decodes audio columns to `{"array": np.ndarray, "sampling_rate": int, "path": str}` (research.md R2). Use `soundfile.write()`, NOT `scipy.io.wavfile` (doesn't handle float32)
- **Prompt IDs are 1-based**: `generate_prompt_id(0)` → `"egy_0001"`, not `"egy_0000"`. The row index is 0-based but the ID is 1-based (data-model.md PromptEntry invariant)
- **`sample_limit` caps total rows, not per-run**: When `sample_limit=100`, the pipeline processes rows 0–99 from the dataset. On resume, it skips IDs already in `prompts.jsonl` within that same 0–99 range (clarification session 2026-05-12)
- **`json.dumps(ensure_ascii=False)`**: REQUIRED for writing Arabic text to JSONL. Without it, Arabic characters are escaped as `\uXXXX` sequences, which breaks downstream consumers
- **Phase 0 is already complete**: `src/config/schema.py` has `PipelineConfig` with `SourceDatasetConfig` (fields: `dataset_id`, `split`, `sample_limit`, `text_column`, `audio_column`). `src/config/loader.py` has `load_config()`. Do NOT modify Phase 0 files
- **Python 3.12 is the runtime**: Use `from __future__ import annotations` if needed, but Python 3.12 natively supports `list[...]`, `dict[...]`, `tuple[...]` type hints without imports
- **Test with `tmp_path`**: pytest provides `tmp_path` fixture for file-based tests. Use it for all writer tests. Use `unittest.mock.patch` for HF dataset and soundfile mocks
