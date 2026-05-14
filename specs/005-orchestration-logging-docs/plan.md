# Phase 5 Implementation Plan: Orchestration, Logging & Documentation

**Branch**: `005-orchestration-logging-docs` | **Date**: 2026-05-12 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/005-orchestration-logging-docs/spec.md`

---

## Summary

Phase 5 provides the single entry point (`run_pipeline.py`) that executes all phases in order with resumability, structured JSONL logging, CLI stage selection, a summary report, comprehensive README documentation, and an automated test suite covering unit and integration scenarios.

---

## Technical Context

**Language/Version**: Python 3.11
**Primary Dependencies**: argparse (stdlib), logging (stdlib), json (stdlib), pydantic (config), pytest (testing)
**Storage**: File-based (JSONL logs, JSON report, JSONL intermediate artifacts) — no database
**Testing**: pytest with fixture-based mocking; GPU-optional integration tests via `@pytest.mark.gpu`
**Target Platform**: Linux server with NVIDIA T4 16GB GPU
**Project Type**: CLI pipeline orchestrator
**Performance Goals**: Pipeline startup < 5s; checkpoint scan < 10s for 4000-entry JSONL
**Constraints**: Must integrate with existing phases (src/extraction, src/synthesis, src/evaluation, src/export); no new runtime dependencies beyond stdlib
**Scale/Scope**: ~1000 prompts × 4 TTS models = ~4000 synthesis+evaluation work items; 3 stages to orchestrate

---

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Configuration-First | ✅ PASS | All orchestration parameters (log_dir, report_path, progress_interval, force_rerun) externalized in new `OrchestrationConfig` section of config.yaml. CLI overrides for output/log dirs. No hard-coded values. |
| II. Quality-First | ✅ PASS | Orchestrator invokes existing quality assessment logic unchanged. No quality gates bypassed. `--force` flag re-runs stages but does not skip quality checks. |
| III. Egyptian Dialect Fidelity | ✅ PASS | Orchestrator delegates to existing phases — no text or audio modification. Dialect fidelity inherited from phases 1-4. README documents Egyptian-specific decisions. |
| IV. Resumability & Reliability | ✅ PASS | Core feature of this phase. Checkpointing via existing JSONL scan, corrupted file detection + re-generation, graceful error handling per stage, resumability across all stages. |
| V. Transparency & Traceability | ✅ PASS | Structured JSONL logging for every event, pipeline report with per-stage statistics, full README documentation of architecture and rationale. |

**Post-Phase 1 re-check**: All gates remain PASS. No violations introduced by design.

---

## Project Structure

### Documentation (this feature)

```text
specs/005-orchestration-logging-docs/
├── plan.md           # This file
├── research.md       # Phase 0 research output
├── data-model.md     # Phase 1 data model
├── quickstart.md     # Phase 1 quickstart
├── contracts/
│   ├── cli-schema.md     # CLI contract
│   ├── log-schema.md     # Log entry contract
│   └── report-schema.md  # Summary report contract
└── tasks.md          # Phase 2 output (/speckit.tasks)
```

### Source Code (repository root)

```text
src/
├── pipeline/
│   ├── __init__.py           # Public API: run_pipeline()
│   ├── orchestrator.py       # Main orchestration logic: stage ordering, checkpoint scan, stage execution
│   ├── checkpoint.py         # JSONL validation + checkpoint state derivation
│   ├── logging_config.py     # Structured JSONL logger setup + custom JsonFormatter
│   ├── reporter.py           # Pipeline report generation (JSON + console table)
│   └── stages.py             # Stage definitions: name, prerequisites, runner function mapping
├── config/
│   └── schema.py             # Extended with OrchestrationConfig
├── extraction/               # Phase 1 (existing)
├── synthesis/                # Phase 2+3 (existing)
├── evaluation/               # Phase 2+3 (existing)
└── export/                   # Phase 4 (existing)

run_pipeline.py               # CLI entry point

tests/
├── unit/
│   ├── test_checkpoint.py    # JSONL corruption detection, completed ID extraction
│   ├── test_stages.py        # Stage dependency validation, valid stage names
│   ├── test_reporter.py      # Report generation, stage aggregation
│   ├── test_logging_config.py # JsonFormatter output, log overwrite behavior
│   └── test_config_orchestration.py # OrchestrationConfig validation
└── integration/
    ├── test_full_pipeline.py  # End-to-end with tiny dataset (GPU)
    ├── test_single_stage.py   # --stage flag execution (GPU)
    └── test_resumability.py   # Partial run → resume (GPU)

README.md                     # Comprehensive pipeline documentation
```

**Structure Decision**: Single project layout consistent with existing `src/` package structure. New `src/pipeline/` module for orchestration logic. `run_pipeline.py` at repository root as the CLI entry point.

---

## Module Design

### 1. `src/pipeline/stages.py` — Stage Registry

Defines the stage dependency graph and maps stage names to their runner functions:

```text
STAGES = {
    "prompts": StageDef(
        name="prompts",
        runner=src.extraction.loader.extract_prompts,
        prerequisites=[],
    ),
    "tts_eval": StageDef(
        name="tts_eval",
        runner=src.synthesis.runner.run_synthesis_and_evaluation,
        prerequisites=["data/prompts.jsonl"],
    ),
    "export": StageDef(
        name="export",
        runner=src.export.runner.run_export,
        prerequisites=["data/quality.jsonl", "data/prompts.jsonl"],
    ),
}
```

- `prerequisites` are file paths relative to the output directory
- Stage execution order for full pipeline: `prompts` → `tts_eval` → `export`
- Invalid stage name lookup → list valid names + exit code 2

### 2. `src/pipeline/checkpoint.py` — Checkpoint State

- `scan_checkpoint(file_path) → CheckpointState` — reads a JSONL file, validates each line
- Returns: valid flag, set of completed (id, model) tuples, corrupted line numbers
- If corrupted: log `corruption_detected` event, delete file, return empty checkpoint
- Used by orchestrator to determine skip sets for each stage

### 3. `src/pipeline/logging_config.py` — Structured Logging

- `setup_logging(log_dir, overwrite=True) → logging.Logger` — configures the pipeline logger
- Custom `JsonFormatter` produces JSONL entries per the log-schema contract
- Overwrites `pipeline.log` on each new run (per clarification Q3)
- Falls back to console-only logging if log_dir is not writable (edge case)
- Also configures console handler with human-readable format for real-time feedback

### 4. `src/pipeline/orchestrator.py` — Main Orchestrator

- `run_pipeline(config, stages_to_run, force=False) → PipelineReport` — core orchestration logic
- Workflow:
  1. Validate configuration (FR-013)
  2. Log `pipeline_start` event
  3. For each stage in order:
     a. Check prerequisites (FR-004) — error if missing
     b. Scan checkpoints (unless `--force`) — determine skip set
     c. Log `stage_start`
     d. Execute stage runner with checkpoint info
     e. Log `stage_complete` (or `stage_error`)
     f. Record stage statistics
  4. Generate and write pipeline report (FR-015)
  5. Log `pipeline_complete`
- Concurrency detection: check for `.pipeline_lock` file, warn if present, create on start, remove on completion (FR concurrent-run edge case)

### 5. `src/pipeline/reporter.py` — Summary Report

- `generate_report(pipeline_run) → dict` — produces report dict from PipelineRun
- `write_report(report, path)` — writes JSON report file
- `print_report_summary(report)` — prints console table

### 6. `run_pipeline.py` — CLI Entry Point

- argparse with flags: `--config`, `--stage`, `--output-dir`, `--log-dir`, `--force`, `--help`
- Loads config via `src.config.loader.load_config()`
- Merges CLI overrides into config (output_dir, log_dir, force_rerun)
- Calls `run_pipeline(config, stages_to_run, force)`
- Exit codes: 0 (success), 1 (error), 2 (invalid args)

### 7. `OrchestrationConfig` — Config Schema Addition

```python
class OrchestrationConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')
    log_dir: str = Field(default="logs", min_length=1)
    report_path: str = Field(default="data/pipeline_report.json", min_length=1)
    progress_interval: int = Field(default=100, ge=1)
    force_rerun: bool = Field(default=False)
```

Add to `PipelineConfig`: `orchestration: OrchestrationConfig = Field(default_factory=OrchestrationConfig)`

---

## Key Implementation Decisions

### 1. Stage Execution is Sequential and Blocking

Each stage runs to completion before the next starts. No parallel stage execution. This matches the GPU memory constraints (one TTS model at a time) and ensures output artifacts are available for prerequisite checking.

### 2. Resumability via JSONL Scan, Not Separate Checkpoint File

Each stage's JSONL output IS the checkpoint. No separate state file to maintain or keep in sync. On startup, scan existing JSONL files to determine what's done. This is consistent with how Phase 2+3 already handles resumability.

### 3. Fresh Log Per Run (Overwrite Mode)

Per clarification Q3, the log file is overwritten on each run. The pipeline report (pipeline_report.json) serves as the persistent record of each run's outcome. Users who need historical logs can archive `pipeline.log` before re-running.

### 4. Concurrency via Advisory Lock File

A `.pipeline_lock` file containing the PID and start time is created when the pipeline starts. If one already exists, a `concurrency_warning` is logged but execution continues (per clarification Q2). The lock file is removed on clean exit.

### 5. Corrupted JSONL → Delete and Re-generate

Per clarification Q1, corrupted JSONL files are detected (line-by-line parse failure), logged, deleted, and the stage re-runs from scratch. This is safe because all data is reproducible from the HF dataset and TTS models.

### 6. No New Runtime Dependencies

Only stdlib modules (argparse, logging, json, pathlib, time) are used for orchestration. pydantic and pytest are already in requirements.txt. This keeps the dependency footprint minimal.

---

## Data Flow

```text
Input:
  config.yaml → PipelineConfig (with OrchestrationConfig)
  CLI args → stage selection, path overrides, force flag

Processing:
  1. Load + validate config
  2. Setup structured logging (overwrite pipeline.log)
  3. Create advisory lock file
  4. For each stage (or selected stage):
     a. Verify prerequisites exist and are valid
     b. Scan checkpoints from existing JSONL files
     c. Execute stage runner (with checkpoint skip set)
     d. Record stage statistics (samples, errors, duration)
  5. Generate pipeline report (JSON + console)
  6. Remove advisory lock file

Output:
  logs/pipeline.log           — structured JSONL event log
  data/pipeline_report.json   — summary report
  console output              — progress + summary table
  (plus all intermediate/final artifacts from individual stages)
```

---

## Error Handling Strategy

| Error | Action |
|-------|--------|
| Config file missing | ERROR — exit code 1, message with expected path |
| Config file malformed | ERROR — exit code 1, show validation errors |
| Invalid `--stage` name | ERROR — exit code 2, list valid names |
| Prerequisite file missing | ERROR — log `prerequisite_missing`, exit code 1 |
| Prerequisite file corrupted | WARN — log `corruption_detected`, delete file, re-run stage |
| Stage runner raises exception | ERROR — log `stage_error`, mark stage as failed, continue to next stage or abort depending on severity |
| Log directory not writable | WARN — fall back to console-only logging |
| Advisory lock exists | WARN — log `concurrency_warning`, continue execution |
| OOM during TTS/ASR | Delegated to existing phase logic (CPU fallback) |
| Pipeline interrupted (SIGINT/SIGTERM) | Remove lock file, log event, exit code 1 |

---

## Testing Strategy

- **Unit tests** (~17 tests): checkpoint scanning, stage validation, report generation, log formatting, config validation — all CPU-only, no GPU
- **Integration tests** (~5 tests): full pipeline, single stage, resumability — GPU required, marked with `@pytest.mark.gpu`
- **Edge case tests**: corrupted JSONL, missing prerequisites, invalid CLI args, concurrent lock detection
- Target: >90% code coverage for `src/pipeline/`
- Integration tests use tiny dataset (5 prompts, 2 models) for speed

---

## Implementation Tasks (Ordered)

### Group A: Infrastructure & Config

| Task | Description | Depends |
|------|-------------|---------|
| T001 | Add `OrchestrationConfig` to `schema.py`, update `PipelineConfig`, update `config.example.yaml` | — |
| T002 | Create `src/pipeline/__init__.py` with public API stubs | — |
| T003 | Write tests for `OrchestrationConfig` — validation, defaults, custom values | T001 |

### Group B: Core Orchestration Modules

| Task | Description | Depends |
|------|-------------|---------|
| T004 | Implement `src/pipeline/stages.py` — stage registry with dependency graph and runner mapping | T002 |
| T005 | Implement `src/pipeline/checkpoint.py` — JSONL validation, checkpoint state derivation, corruption detection | T002 |
| T006 | Implement `src/pipeline/logging_config.py` — JsonFormatter, log setup, overwrite mode, console fallback | T002 |
| T007 | Implement `src/pipeline/reporter.py` — report generation (JSON + console table) | T002 |
| T008 | Write tests for `stages.py` — valid names, dependency chain, missing prerequisite detection | T004 |
| T009 | Write tests for `checkpoint.py` — valid JSONL, corrupted JSONL, empty file, partial corruption | T005 |
| T010 | Write tests for `logging_config.py` — JSON format, overwrite behavior, console fallback | T006 |
| T011 | Write tests for `reporter.py` — report generation, stage aggregation, status derivation | T007 |

### Group C: Orchestrator

| Task | Description | Depends |
|------|-------------|---------|
| T012 | Implement `src/pipeline/orchestrator.py` — main orchestration logic with stage ordering, checkpoint integration, concurrency lock | T004, T005, T006, T007 |
| T013 | Implement `run_pipeline.py` — CLI entry point with argparse, config loading, override merging | T012 |
| T014 | Write tests for `orchestrator.py` — mock stage runners, verify ordering, checkpoint skipping, error handling, lock file | T012 |
| T015 | Write tests for `run_pipeline.py` — CLI argument parsing, invalid stage name, config path override, force flag | T013 |

### Group D: Integration Tests

| Task | Description | Depends |
|------|-------------|---------|
| T016 | Integration test: full pipeline on tiny dataset (5 prompts, 2 models) — verify all output artifacts | T013 |
| T017 | Integration test: single stage execution (`--stage export`) — verify only export runs | T013 |
| T018 | Integration test: resumability — partial run → interrupt → re-run — verify skipped work | T013 |
| T019 | Integration test: corrupted JSONL detection + re-generation | T013 |
| T020 | Integration test: invalid CLI args — verify error messages and exit codes | T013 |

### Group E: Documentation

| Task | Description | Depends |
|------|-------------|---------|
| T021 | Write `README.md` — architecture diagram (Mermaid), 8 rationale topics, Egyptian dialect decisions, setup instructions, output formats, stage reference | T012, T013 |
| T022 | Verify README completeness against SC-008 checklist (all 8 topics covered) | T021 |
