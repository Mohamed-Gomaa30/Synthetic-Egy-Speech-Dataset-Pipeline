# Tasks: Orchestration, Logging & Documentation

**Input**: Design documents from `/specs/005-orchestration-logging-docs/`
**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/

**Tests**: Spec FR-008 and FR-009 explicitly require unit and integration tests. Test tasks are included.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Single project**: `src/`, `tests/` at repository root
- New orchestration module: `src/pipeline/`
- CLI entry point: `run_pipeline.py` at repository root

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization — config schema extension and module scaffolding

- [ ] T001 Add `OrchestrationConfig` class to `src/config/schema.py` with fields: log_dir (str, default="logs"), report_path (str, default="data/pipeline_report.json"), progress_interval (int, default=100, ge=1), force_rerun (bool, default=False); add `orchestration: OrchestrationConfig = Field(default_factory=OrchestrationConfig)` to `PipelineConfig`
- [ ] T002 [P] Add `orchestration` section to `config.example.yaml` with all OrchestrationConfig defaults documented
- [ ] T003 [P] Create `src/pipeline/__init__.py` with public API stub: `from src.pipeline.orchestrator import run_pipeline`
- [ ] T004 [P] Create `tests/unit/` directory structure and `conftest.py` with shared fixtures (temp directory, sample config)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core modules that all user stories depend on — stage registry, checkpoint scanning, logging, and reporting

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [ ] T005 Implement `src/pipeline/stages.py` — define `StageDef` dataclass with fields: name (str), runner (callable), prerequisites (list[str]); create `STAGES` dict mapping "prompts", "tts_eval", "export" to their StageDef instances using existing runner functions from `src/extraction/loader.py`, `src/synthesis/runner.py`, `src/export/runner.py`; define `STAGE_ORDER` list and `validate_stage_name()` function per `contracts/cli-schema.md`
- [ ] T006 [P] Implement `src/pipeline/checkpoint.py` — define `CheckpointState` dataclass (file_path, valid, completed_ids, total_lines, corrupted_lines); implement `scan_checkpoint(file_path) -> CheckpointState` that reads JSONL line-by-line, catches JSON parse errors, returns state; implement `handle_corruption(checkpoint, logger)` that logs `corruption_detected`, deletes corrupted file, returns empty checkpoint per `data-model.md` entity 4
- [ ] T007 [P] Implement `src/pipeline/logging_config.py` — define `JsonFormatter(logging.Formatter)` that formats log records as JSON per `contracts/log-schema.md` (timestamp, stage, event, level, message, details); implement `setup_logging(log_dir, overwrite=True) -> logging.Logger` that creates file handler (overwrite mode) + console handler, handles unwritable log_dir gracefully per edge case in spec
- [ ] T008 [P] Implement `src/pipeline/reporter.py` — define `generate_report(run_data) -> dict` per `contracts/report-schema.md` schema (pipeline_status, started_at, completed_at, total_duration_sec, stages dict); implement `write_report(report, path)` that writes pretty-printed JSON; implement `print_report_summary(report)` that prints a console table of per-stage statistics
- [ ] T009 Write unit tests for `src/pipeline/stages.py` in `tests/unit/test_stages.py` — test valid stage names return StageDef, invalid name raises ValueError with valid names listed, STAGE_ORDER is correct, prerequisite paths are correct per `contracts/cli-schema.md`
- [ ] T010 [P] Write unit tests for `src/pipeline/checkpoint.py` in `tests/unit/test_checkpoint.py` — test valid JSONL returns correct completed_ids, corrupted JSONL returns valid=False with corrupted_lines, empty file returns empty completed_ids, partially corrupted JSONL (last line truncated) triggers corruption handling
- [ ] T011 [P] Write unit tests for `src/pipeline/logging_config.py` in `tests/unit/test_logging_config.py` — test JsonFormatter output is valid JSON with required fields per `contracts/log-schema.md`, overwrite mode clears previous log, unwritable log_dir falls back to console-only
- [ ] T012 [P] Write unit tests for `src/pipeline/reporter.py` in `tests/unit/test_reporter.py` — test report dict matches `contracts/report-schema.md` schema, all-stages-completed yields status "completed", any-failed yields "failed", partial yields "partial", console output contains stage names and durations
- [ ] T013 Write unit tests for `OrchestrationConfig` in `tests/unit/test_config_orchestration.py` — test defaults (log_dir="logs", report_path="data/pipeline_report.json", progress_interval=100, force_rerun=False), custom values, validation (progress_interval>=1, log_dir non-empty, report_path ends .json), integration with PipelineConfig

**Checkpoint**: Foundation ready — stages, checkpoint, logging, and reporter modules are implemented and tested. User story implementation can now begin.

---

## Phase 3: User Story 1 - Full Pipeline Execution (Priority: P1) 🎯 MVP

**Goal**: Single command runs all pipeline stages in order with resumability and a summary report

**Independent Test**: Run `python run_pipeline.py` on a small dataset and verify all output artifacts (`prompts.jsonl`, `manifest.jsonl`, `quality.jsonl`, `best_selection.jsonl`, `model_comparison.jsonl`) are produced, plus `logs/pipeline.log` and `data/pipeline_report.json`

### Implementation for User Story 1

- [ ] T014 [US1] Implement `src/pipeline/orchestrator.py` — define `run_pipeline(config: PipelineConfig, stages_to_run: list[str] | None = None, force: bool = False) -> dict` that: (1) creates PipelineRun tracking object per `data-model.md` entity 1, (2) calls `setup_logging()`, (3) creates advisory `.pipeline_lock` file with PID + timestamp (logs `concurrency_warning` if exists), (4) iterates STAGE_ORDER calling each stage's runner, (5) checks prerequisites via `stages.py` before each stage (logs `prerequisite_missing` if absent), (6) scans checkpoints via `checkpoint.py` unless force=True, (7) logs `stage_start`/`stage_complete`/`stage_error` per `contracts/log-schema.md`, (8) records StageExecution per `data-model.md` entity 2, (9) calls `reporter.generate_report()` and `reporter.write_report()`, (10) removes lock file, (11) returns report dict
- [ ] T015 [US1] Implement `run_pipeline.py` at repository root — argparse CLI per `contracts/cli-schema.md` with flags `--config` (default "config.yaml"), `--stage` (validates against STAGES dict, exit code 2 if invalid), `--output-dir`, `--log-dir`, `--force`; loads config via `src.config.loader.load_config()`, merges CLI overrides (output_dir, log_dir, force_rerun), calls `run_pipeline()`, prints summary, exits with code 0/1/2
- [ ] T016 [US1] Add SIGINT/SIGTERM signal handlers in `src/pipeline/orchestrator.py` — on interrupt: log event, remove `.pipeline_lock`, set pipeline status to "failed", write partial report, exit code 1
- [ ] T017 [US1] Write unit tests for `src/pipeline/orchestrator.py` in `tests/unit/test_orchestrator.py` — test stage ordering (mock runners, verify called in STAGE_ORDER), test checkpoint skipping (pre-populated JSONL → stage runner not called for completed items), test force=True skips checkpoint scan, test lock file creation/removal, test lock file exists → concurrency_warning logged, test missing prerequisite → prerequisite_missing logged + pipeline fails, test partial stage failure → stage marked failed but pipeline continues if non-fatal
- [ ] T018 [US1] Write unit tests for `run_pipeline.py` in `tests/unit/test_cli.py` — test argparse: default config path, --stage valid name, --stage invalid name → exit code 2 + valid names listed, --output-dir override, --log-dir override, --force flag, --config missing file → exit code 1

**Checkpoint**: At this point, User Story 1 should be fully functional — `python run_pipeline.py` executes all stages, logs events, and produces a summary report.

---

## Phase 4: User Story 2 - Selective Stage Execution (Priority: P2)

**Goal**: CLI `--stage` flag runs only the specified stage with prerequisite validation

**Independent Test**: Run `python run_pipeline.py --stage export` with existing intermediate outputs and verify only export stage runs; run with missing prerequisites and verify clear error message

### Implementation for User Story 2

- [ ] T019 [US2] Extend `src/pipeline/orchestrator.py` `run_pipeline()` to accept `stages_to_run` list — when non-empty, execute only those stages in STAGE_ORDER sequence, validate prerequisites for each selected stage (if running "export" without quality.jsonl, log `prerequisite_missing` and fail), support running a single stage independently
- [ ] T020 [US2] Update `run_pipeline.py` argparse — connect `--stage` argument to `stages_to_run` parameter in `run_pipeline()`, validate stage name against `stages.validate_stage_name()` before execution, exit code 2 with valid names on invalid input per FR-010
- [ ] T021 [US2] Write unit tests for selective stage execution in `tests/unit/test_orchestrator.py` — test `--stage prompts` runs only prompts, test `--stage export` with prerequisites present runs only export, test `--stage export` without quality.jsonl fails with prerequisite_missing, test `--stage tts_eval` with prompts.jsonl present runs only tts_eval

**Checkpoint**: At this point, User Stories 1 AND 2 should both work independently — full pipeline and single-stage execution.

---

## Phase 5: User Story 3 - Structured Log Monitoring (Priority: P3)

**Goal**: Every pipeline event is captured in a structured JSONL log file with consistent, machine-parseable format

**Independent Test**: Run the pipeline and verify `logs/pipeline.log` contains JSONL entries for every stage transition and error event, with correct schema per `contracts/log-schema.md`

### Implementation for User Story 3

- [ ] T022 [US3] Add progress logging to orchestrator in `src/pipeline/orchestrator.py` — log `stage_progress` events every `config.orchestration.progress_interval` samples during TTS/ASR stages, include completed/total/percentage in details dict per `contracts/log-schema.md` progress event schema
- [ ] T023 [US3] Add error-detail logging to orchestrator in `src/pipeline/orchestrator.py` — catch stage runner exceptions, log `stage_error` events with sample_id, model, error_type, error_message in details dict per `contracts/log-schema.md` error event schema
- [ ] T024 [US3] Add `config_validated` and `pipeline_start`/`pipeline_complete` events to orchestrator — log at pipeline start (after config validation) and pipeline end, include run_id and config_path in details per `contracts/log-schema.md`
- [ ] T025 [US3] Write unit tests for structured log output in `tests/unit/test_logging_config.py` — test that a full mock pipeline run produces entries for: pipeline_start, config_validated, stage_start (per stage), stage_progress, stage_complete (per stage), pipeline_complete; test all entries are valid JSON; test entries are in chronological order; test log file is overwritten (not appended) on new run

**Checkpoint**: All pipeline events are now captured in structured JSONL. User Stories 1-3 independently functional.

---

## Phase 6: User Story 4 - Comprehensive Documentation (Priority: P4)

**Goal**: README.md enables a new team member to understand the pipeline and run it without additional guidance

**Independent Test**: Review README for all required sections per SC-008 (8 rationale topics) and verify setup instructions are complete

### Implementation for User Story 4

- [ ] T026 [US4] Write `README.md` at repository root — include: (1) Overview with Mermaid architecture diagram showing 3-stage data flow, (2) Design Rationale with 8 sub-sections: real corpus choice, four-model ensemble, sequential evaluation, degradation metrics, Hugging Face integration, no manual review, Egyptian dialect decisions, output format usage, (3) Egyptian Dialect Decisions section covering code-switching, normalisation, ASR model choice, (4) Quick Start with prerequisites, install, configure, run commands, (5) Configuration Reference table for all config sections, (6) Stage Reference table per `quickstart.md`, (7) Output Formats with JSONL schemas and examples, (8) Resumability & Checkpointing explanation, (9) Testing instructions, (10) Troubleshooting for common errors
- [ ] T027 [US4] Verify README completeness against SC-008 checklist — confirm all 8 design rationale topics are present, setup instructions are self-contained, output format schemas match actual files

**Checkpoint**: Documentation is complete. User Stories 1-4 independently functional.

---

## Phase 7: User Story 5 - Automated Test Suite (Priority: P5)

**Goal**: Unit and integration tests provide regression protection for the pipeline

**Independent Test**: Run `pytest` and verify all unit and integration tests pass

### Implementation for User Story 5

- [ ] T028 [US5] Create integration test `tests/integration/test_full_pipeline.py` — mark with `@pytest.mark.gpu`, run full pipeline on tiny dataset (5 prompts, 2 models) via `run_pipeline.py`, verify all output artifacts exist (`prompts.jsonl`, `manifest.jsonl`, `quality.jsonl`, `best_selection.jsonl`, `model_comparison.jsonl`), verify `pipeline.log` contains pipeline_start and pipeline_complete events, verify `pipeline_report.json` has status "completed"
- [ ] T029 [P] [US5] Create integration test `tests/integration/test_single_stage.py` — mark with `@pytest.mark.gpu`, pre-populate `data/prompts.jsonl` and `data/quality.jsonl`, run `python run_pipeline.py --stage export`, verify only export stage runs and output files are created, verify no TTS/ASR models loaded
- [ ] T030 [P] [US5] Create integration test `tests/integration/test_resumability.py` — mark with `@pytest.mark.gpu`, run pipeline until partial completion (some manifest.jsonl entries exist), interrupt, re-run pipeline, verify completed items are skipped and pipeline completes, verify report shows non-zero skipped count
- [ ] T031 [P] [US5] Create integration test for corruption detection in `tests/integration/test_resumability.py` — truncate an existing JSONL file, run pipeline, verify `corruption_detected` event in log, verify file is re-generated
- [ ] T032 [P] [US5] Create integration test for invalid CLI args in `tests/integration/test_full_pipeline.py` — run `python run_pipeline.py --stage invalid_name`, verify exit code 2 and valid stage names listed in stderr; run with missing config file, verify exit code 1

**Checkpoint**: All user stories complete — full pipeline, selective execution, structured logging, documentation, and test suite.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Final validation and cleanup

- [ ] T033 Run `pytest tests/unit/ -v` and verify all unit tests pass without GPU
- [ ] T034 Run `pytest -v --tb=short` and verify full test suite passes (if GPU available)
- [ ] T035 Verify `quickstart.md` instructions match actual CLI behavior — every command in quickstart runs successfully
- [ ] T036 Verify `pipeline_report.json` output matches `contracts/report-schema.md` schema by running pipeline and comparing output

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion — BLOCKS all user stories
- **User Stories (Phases 3-7)**: All depend on Foundational phase completion
- **Polish (Phase 8)**: Depends on all user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Can start after Foundational — No dependencies on other stories
- **User Story 2 (P2)**: Can start after Foundational — Extends US1 orchestrator, but independently testable
- **User Story 3 (P3)**: Can start after Foundational — Extends US1/US2 logging, but independently testable
- **User Story 4 (P4)**: Can start after Foundational — Documentation only, no code dependencies on other stories
- **User Story 5 (P5)**: Depends on US1-US3 being implemented (integration tests need working pipeline)

### Within Each User Story

- Orchestrator before CLI entry point (T014 before T015)
- Core implementation before tests (T014 before T017)
- Documentation can be written in parallel with other stories (T026-T027)

### Parallel Opportunities

- **Setup**: T002, T003, T004 can run in parallel
- **Foundational**: T006, T007, T008 can run in parallel (different files)
- **Foundational tests**: T010, T011, T012, T013 can run in parallel
- **US5 integration tests**: T029, T030, T031, T032 can run in parallel
- **US4 documentation**: T026 can run in parallel with US2/US3 implementation

---

## Parallel Example: Foundational Phase

```bash
# Launch all core modules in parallel (different files):
Task T006: "Implement src/pipeline/checkpoint.py"
Task T007: "Implement src/pipeline/logging_config.py"
Task T008: "Implement src/pipeline/reporter.py"

# Then launch all foundational tests in parallel:
Task T010: "Write tests for checkpoint.py"
Task T011: "Write tests for logging_config.py"
Task T012: "Write tests for reporter.py"
```

## Parallel Example: User Story 5

```bash
# Launch all integration tests in parallel (different test files):
Task T029: "Integration test for single stage execution"
Task T030: "Integration test for resumability"
Task T031: "Integration test for corruption detection"
Task T032: "Integration test for invalid CLI args"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001-T004)
2. Complete Phase 2: Foundational (T005-T013)
3. Complete Phase 3: User Story 1 (T014-T018)
4. **STOP and VALIDATE**: Run `python run_pipeline.py` and verify all output artifacts produced
5. Deploy/demo if ready — this is a working pipeline orchestrator

### Incremental Delivery

1. Complete Setup + Foundational → Foundation ready
2. Add User Story 1 → Full pipeline works → **MVP!**
3. Add User Story 2 → Selective stage execution → iterate faster
4. Add User Story 3 → Structured logging → operational visibility
5. Add User Story 4 → README documentation → team onboarding
6. Add User Story 5 → Integration tests → regression protection
7. Each story adds value without breaking previous stories

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- Integration tests (T028-T032) require GPU — marked with `@pytest.mark.gpu`
- Unit tests (T009-T013, T017-T018, T021, T025) run without GPU
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
