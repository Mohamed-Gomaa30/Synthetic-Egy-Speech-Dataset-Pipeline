# Tasks: Phase 4 — Training-Ready Export

**Input**: Design documents from `/specs/004-training-export/`
**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/

**Tests**: Test tasks included per plan.md testing strategy (>90% coverage target for `src/export/`).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Source code**: `src/export/`, `src/config/`
- **Tests**: `tests/unit/export/`, `tests/integration/`
- **Config**: `config.example.yaml`, `requirements.txt`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Config schema extension, dependency addition, and module stubs

- [ ] T001 Add `ExportConfig` class with fields `output_dir`, `sample_size`, `include_training_manifest` to `src/config/schema.py` and add `export: ExportConfig` field to `PipelineConfig`
- [ ] T002 [P] Add `pandas>=2.0` to `requirements.txt`
- [ ] T003 [P] Add `export` section with `output_dir`, `sample_size`, `include_training_manifest` defaults to `config.example.yaml`
- [ ] T004 Create `src/export/__init__.py` with public API stub exposing `run_export`

**Checkpoint**: ExportConfig available, dependencies ready, module stub created

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core data-loading utilities that ALL user stories depend on

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [ ] T005 Implement `_load_quality_entries()` in `src/export/runner.py` — read `data/quality.jsonl`, parse JSONL, handle corrupted lines (warn + skip), return list of dicts
- [ ] T006 [P] Implement `_load_prompts_lookup()` in `src/export/runner.py` — read `data/prompts.jsonl`, build dict `{id: {text, original_audio_path}}`, handle missing file (error)
- [ ] T007 [P] Implement `_group_by_prompt()` in `src/export/runner.py` — group quality entries by `id`, deduplicate by `(id, model)` with last-occurrence-wins, warn on duplicates
- [ ] T008 Write tests for data loading in `tests/unit/export/test_runner_load.py` — quality.jsonl parsing, corrupted lines, prompts lookup, grouping, deduplication, empty input

**Checkpoint**: Foundation ready — quality data can be loaded, grouped, and deduplicated

---

## Phase 3: User Story 1 - Select Best Synthetic Sample per Prompt (Priority: P1) 🎯 MVP

**Goal**: For each prompt, automatically pick the highest-quality synthetic audio across all TTS models and write `best_selection.jsonl`

**Independent Test**: Provide quality.jsonl with 3 prompts × 2 models (mixed accepted/rejected), verify each prompt has exactly one entry in best_selection.jsonl with correct model and selection_reason

### Tests for User Story 1

- [ ] T009 [P] [US1] Write unit tests for selection logic in `tests/unit/export/test_selector.py` — lowest degradation, MOS tiebreak, CER tiebreak, alphabetical tiebreak, all rejected fallback, all null degradation, all null MOS, mixed nulls, single model, empty entries

### Implementation for User Story 1

- [ ] T010 [US1] Implement `select_best()` in `src/export/selector.py` — 3-tier priority (lowest wer_degradation → highest mos tiebreak → lowest synth_cer → alphabetical), fallback for no accepted (lowest synth_wer), null-degradation branch, return selected entry + selection_reason string (depends on T009 tests failing)
- [ ] T011 [US1] Implement `write_best_selection()` in `src/export/writer.py` — write one JSON line per prompt to `best_selection.jsonl` with all 16 required fields (id, text, original_audio, real_wer, real_cer, best_model, best_audio, best_synth_wer, best_synth_cer, best_wer_degradation, best_cer_degradation, best_duration, best_silence_ratio, best_mos, best_mcd, selection_reason), create output dir, overwrite on re-run
- [ ] T012 [P] [US1] Write unit tests for writer in `tests/unit/export/test_writer.py` — best_selection.jsonl field presence, overwrite on re-run, empty input produces empty file

**Checkpoint**: User Story 1 complete — best_selection.jsonl is generated with correct best model per prompt

---

## Phase 4: User Story 2 - Build Full Model Comparison Dataset (Priority: P2)

**Goal**: Produce model_comparison.jsonl with one entry per prompt, grouping all TTS models' metrics and acceptance status

**Independent Test**: Provide quality.jsonl with 3 prompts × 4 models, verify model_comparison.jsonl has 3 entries each with all 4 model keys (empty dict for missing models)

### Tests for User Story 2

- [ ] T013 [P] [US2] Write unit tests for comparison builder in `tests/unit/export/test_comparison.py` — all models present, missing model (empty dict), real_wer from first available entry, rejected model included with accepted:false, duplicate (id,model) handling

### Implementation for User Story 2

- [ ] T014 [US2] Implement `build_comparison_entry()` in `src/export/comparison.py` — build entry with id, text, original_audio, real_wer, real_cer from first available model, models dict keyed by all configured model names (empty dict for missing) (depends on T013 tests failing)
- [ ] T015 [US2] Implement `write_model_comparison()` in `src/export/writer.py` — write one JSON line per prompt to `model_comparison.jsonl`, create output dir, overwrite on re-run
- [ ] T016 [P] [US2] Write unit tests for comparison writer in `tests/unit/export/test_writer.py` — model_comparison.jsonl format, all model keys present, overwrite on re-run

**Checkpoint**: User Story 2 complete — model_comparison.jsonl is generated with all models per prompt

---

## Phase 5: User Story 3 - Generate Comparison Tables and Statistics (Priority: P3)

**Goal**: Generate per_model_comparison.csv and best_selection_stats.csv with aggregated metrics

**Independent Test**: Run export on known quality data, verify CSV tables contain correct mean WER, acceptance rates, and selection counts

### Tests for User Story 3

- [ ] T017 [P] [US3] Write unit tests for table generation in `tests/unit/export/test_tables.py` — per-model aggregation, acceptance rate calculation, selection_reason_breakdown as JSON string, empty input, null metric handling (excluded from means)

### Implementation for User Story 3

- [ ] T018 [US3] Implement `generate_per_model_comparison()` in `src/export/tables.py` — group quality entries by model, compute Num_Samples, Mean_Real_WER, Mean_Synth_WER, Mean_WER_Degradation, Mean_Duration_Diff, Mean_Silence_Ratio, Acceptance_Rate, Mean_MOS, Mean_MCD; use pandas with csv-module fallback (depends on T017 tests failing)
- [ ] T019 [US3] Implement `generate_best_selection_stats()` in `src/export/tables.py` — group best_selection entries by best_model, compute Num_Selected, Mean_WER_Degradation, Mean_MOS, Mean_MCD, Selection_Reason_Breakdown (JSON string mapping reason→count)
- [ ] T020 [US3] Implement `write_per_model_csv()` and `write_best_selection_csv()` in `src/export/writer.py` — write CSV rows to `training_dataset/tables/per_model_comparison.csv` and `training_dataset/tables/best_selection_stats.csv`, create tables/ subdir
- [ ] T021 [P] [US3] Write unit tests for CSV writers in `tests/unit/export/test_writer.py` — CSV file creation, header match, overwrite on re-run

**Checkpoint**: User Story 3 complete — both CSV tables generated with correct aggregations

---

## Phase 6: User Story 4 - Produce Aggregate Dataset Information (Priority: P4)

**Goal**: Generate dataset_info.json with aggregate counts, durations, and key statistics

**Independent Test**: Run export, verify dataset_info.json reports correct counts, durations, and acceptance rates

### Implementation for User Story 4

- [ ] T022 [US4] Implement `generate_dataset_info()` in `src/export/dataset_info.py` — compute best_selection count, total/mean duration, models_used distribution, selection_reasons distribution, model_comparison count, acceptance_rate_by_model, generated_at timestamp
- [ ] T023 [US4] Implement `write_dataset_info()` in `src/export/writer.py` — write JSON to `training_dataset/dataset_info.json`
- [ ] T024 [P] [US4] Write unit tests for dataset_info in `tests/unit/export/test_dataset_info.py` — correct totals, model distribution, acceptance rates, empty input, timestamp format

**Checkpoint**: User Story 4 complete — dataset_info.json with aggregate statistics

---

## Phase 7: User Story 5 - Create Sample Subsets for Quick Review (Priority: P5)

**Goal**: Create curated audio-text pair subsets in samples/best_selected/ and samples/all_models/

**Independent Test**: Run export with sample_size=20, verify 20 audio-text pairs in best_selected and 20 prompt groups in all_models

### Implementation for User Story 5

- [ ] T025 [US5] Implement `create_best_selected_samples()` in `src/export/samples.py` — copy first N best-selected WAV files to `training_dataset/samples/best_selected/`, write `metadata.jsonl` with id, text, best_model, best_audio; skip missing audio files with warning
- [ ] T026 [US5] Implement `create_all_models_samples()` in `src/export/samples.py` — for first N prompts, copy all models' WAV files into `training_dataset/samples/all_models/{id}/`, write `metadata.json` per prompt; skip missing audio files with warning
- [ ] T027 [P] [US5] Write unit tests for samples in `tests/unit/export/test_samples.py` — correct sample count, missing audio skip, sample_size > entries (use all), metadata format, directory structure

**Checkpoint**: User Story 5 complete — sample subsets created for quick review

---

## Phase 8: User Story 6 - Structure Output for Hugging Face Upload (Priority: P6)

**Goal**: Ensure training_dataset/ directory contains all required files in HF-compatible layout, plus optional training_manifest.jsonl

**Independent Test**: Verify training_dataset/ contains all required files after export

### Implementation for User Story 6

- [ ] T028 [US6] Implement `write_training_manifest()` in `src/export/writer.py` — write simplified JSONL to `training_dataset/training_manifest.jsonl` with fields id, text, audio_path (from best_selection entries), gated by `config.export.include_training_manifest`
- [ ] T029 [US6] Implement `run_export()` orchestrator in `src/export/runner.py` — call all sub-modules in order: load quality → load prompts → group by prompt → select best → build comparison → write best_selection → write model_comparison → generate tables → generate dataset_info → create samples → write training_manifest → log summary; handle missing quality.jsonl (error), empty quality.jsonl (warn + empty outputs), missing prompts.jsonl (error)
- [ ] T030 [P] [US6] Write integration tests for full export pipeline in `tests/integration/test_export_pipeline.py` — 3 prompts × 2 models with mocked file I/O, verify all output files present in training_dataset/, verify directory structure matches HF layout

**Checkpoint**: User Story 6 complete — training_dataset/ fully structured for HF upload

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: Edge-case validation and robustness testing

- [ ] T031 E2E test: all samples rejected → verify fallback selection in `best_selection.jsonl` in `tests/integration/test_export_edge_cases.py`
- [ ] T032 [P] E2E test: missing audio files → verify best_selection paths still written, sample subsets skip missing in `tests/integration/test_export_edge_cases.py`
- [ ] T033 [P] E2E test: duplicate (id, model) in quality.jsonl → verify last-occurrence-wins in `tests/integration/test_export_edge_cases.py`
- [ ] T034 [P] E2E test: null wer_degradation for all models → verify synth_wer-based selection in `tests/integration/test_export_edge_cases.py`
- [ ] T035 E2E test: re-run export → verify idempotent overwrite with identical results in `tests/integration/test_export_edge_cases.py`
- [ ] T036 [P] E2E test: empty quality.jsonl → verify graceful handling with empty output files in `tests/integration/test_export_edge_cases.py`
- [ ] T037 Run all tests and verify >90% coverage for `src/export/`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion — BLOCKS all user stories
- **US1 (Phase 3)**: Depends on Foundational — core selection logic
- **US2 (Phase 4)**: Depends on Foundational — can run in parallel with US1
- **US3 (Phase 5)**: Depends on US1 + US2 (needs best_selection entries + quality entries for tables)
- **US4 (Phase 6)**: Depends on US1 + US2 (needs best_selection + comparison entries)
- **US5 (Phase 7)**: Depends on US1 (needs best_selection entries for sample copy)
- **US6 (Phase 8)**: Depends on US1–US5 (orchestrates all sub-modules)
- **Polish (Phase 9)**: Depends on US6 (full pipeline must work first)

### User Story Dependencies

- **US1 (P1)**: Depends on Foundational only — no cross-story dependencies
- **US2 (P2)**: Depends on Foundational only — independent of US1
- **US3 (P3)**: Depends on US1 + US2 (needs their output data)
- **US4 (P4)**: Depends on US1 + US2 (needs their output data)
- **US5 (P5)**: Depends on US1 (needs best_selection entries)
- **US6 (P6)**: Depends on US1–US5 (orchestrates everything)

### Within Each User Story

- Tests written FIRST, must FAIL before implementation
- Selection logic before writer
- Writer before integration

### Parallel Opportunities

- T002, T003 can run in parallel with T001 (different files)
- T005, T006, T007 can run in parallel within Phase 2 (different functions)
- US1 and US2 can be implemented in parallel (different modules: selector.py vs comparison.py)
- T024, T027 can run in parallel with their sibling tasks (different test files)
- T032–T036 can all run in parallel (different edge cases, same test file but different test functions)

---

## Parallel Example: User Story 1 + User Story 2

```bash
# After Foundational phase completes, launch US1 and US2 in parallel:

# US1 track:
Task T009: "Write unit tests for selection logic in tests/unit/export/test_selector.py"
Task T010: "Implement select_best() in src/export/selector.py"
Task T011: "Implement write_best_selection() in src/export/writer.py"

# US2 track (parallel):
Task T013: "Write unit tests for comparison builder in tests/unit/export/test_comparison.py"
Task T014: "Implement build_comparison_entry() in src/export/comparison.py"
Task T015: "Implement write_model_comparison() in src/export/writer.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001–T004)
2. Complete Phase 2: Foundational (T005–T008)
3. Complete Phase 3: User Story 1 (T009–T012)
4. **STOP and VALIDATE**: Run selector tests, verify best_selection.jsonl generation
5. Deploy/demo: Best-selection export is the core training data output

### Incremental Delivery

1. Setup + Foundational → Foundation ready
2. Add US1 → Test independently → Best-selection export works (MVP!)
3. Add US2 → Test independently → Model comparison also works
4. Add US3 → Test independently → CSV tables generated
5. Add US4 → Test independently → Dataset info generated
6. Add US5 → Test independently → Sample subsets created
7. Add US6 → Test independently → Full orchestrator + HF layout
8. Polish → Edge-case E2E tests pass

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story is independently completable and testable
- Tests must fail before implementing (TDD)
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- Export phase is CPU-only — no GPU needed for any task
- `pandas` is used for CSV aggregation but csv module fallback exists
