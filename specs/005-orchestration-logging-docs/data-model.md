# Phase 5 Data Model: Orchestration, Logging & Documentation

**Branch**: `005-orchestration-logging-docs`
**Date**: 2026-05-12

---

## Entities

### 1. PipelineRun

Represents a single end-to-end or partial execution of the pipeline.

| Field | Type | Description |
|-------|------|-------------|
| run_id | str | Unique identifier (timestamp-based, e.g., `20260512-143000`) |
| started_at | datetime | Pipeline start time (UTC) |
| completed_at | datetime or None | Pipeline completion time; None if still running or failed |
| status | enum: `running`, `completed`, `failed`, `partial` | Current pipeline status |
| stages | list[StageExecution] | Ordered list of stage executions in this run |
| config_path | str | Path to the configuration file used |
| output_dir | str | Resolved output directory path |
| log_dir | str | Resolved log directory path |

**Lifecycle**: Created at pipeline startup → `running` → `completed` or `failed`. Individual stages may be `skipped` if already done.

**Validation Rules**:
- `started_at` must be set on creation
- `completed_at` must be None when status is `running`
- `completed_at` must be set when status is `completed` or `failed`
- `stages` must contain at least one entry

---

### 2. StageExecution

Represents the execution of a single pipeline stage within a run.

| Field | Type | Description |
|-------|------|-------------|
| name | str | Stage identifier (one of: `prompts`, `tts_eval`, `export`) |
| status | enum: `pending`, `running`, `completed`, `failed`, `skipped` | Stage execution status |
| started_at | datetime or None | Stage start time; None if pending/skipped |
| completed_at | datetime or None | Stage completion time; None if pending/running/failed |
| samples_processed | int | Number of work items processed in this stage |
| samples_skipped | int | Number of work items skipped (already complete) |
| errors | int | Number of errors encountered |
| prerequisites | list[str] | List of file paths this stage requires before execution |

**Relationships**: Belongs to PipelineRun (many-to-one). Each PipelineRun has 1-3 StageExecution entries.

**Validation Rules**:
- `name` must be one of the valid stage names
- If `status` is `skipped`, `samples_processed` must be 0
- If `status` is `completed`, `started_at` and `completed_at` must both be set

---

### 3. LogEntry

A single structured event record in the pipeline log.

| Field | Type | Description |
|-------|------|-------------|
| timestamp | str (ISO 8601) | Event time in UTC (e.g., `2026-05-12T14:30:00.123Z`) |
| stage | str or None | Stage name producing this event; None for pipeline-level events |
| event | enum | Event type (see below) |
| level | enum: `DEBUG`, `INFO`, `WARNING`, `ERROR` | Log severity |
| message | str | Human-readable event description |
| details | dict | Additional context (sample_id, model_name, error_type, etc.) |

**Event types**:
- `pipeline_start` — pipeline begins execution
- `stage_start` — a stage begins
- `stage_progress` — periodic progress update (e.g., 100/1000 prompts processed)
- `stage_complete` — a stage finishes
- `stage_error` — an error within a stage
- `pipeline_complete` — pipeline finishes
- `corruption_detected` — corrupted JSONL file detected
- `concurrency_warning` — another pipeline instance detected
- `config_validated` — configuration file validated successfully
- `prerequisite_missing` — required input file not found

**Validation Rules**:
- `timestamp` must be valid ISO 8601
- `event` must be one of the defined enum values
- `level` must be one of the defined severity values
- `message` must be non-empty

---

### 4. CheckpointState

The resumability state derived from existing output files.

| Field | Type | Description |
|-------|------|-------------|
| file_path | str | Path to the JSONL file being checked |
| valid | bool | Whether the file is parseable (not corrupted) |
| completed_ids | set[str] | Set of (id, model) or id strings already present in the file |
| total_lines | int | Number of valid lines in the file |
| corrupted_lines | list[int] | Line numbers that failed JSON parsing (empty if valid) |

**Relationships**: Referenced by StageExecution to determine which work items to skip.

**Validation Rules**:
- `file_path` must be a valid path string
- If `valid` is False, `corrupted_lines` must be non-empty
- `completed_ids` must be unique within a file

---

### 5. PipelineReport

The final summary report produced upon pipeline completion.

| Field | Type | Description |
|-------|------|-------------|
| pipeline_status | enum: `completed`, `failed`, `partial` | Overall pipeline result |
| started_at | datetime | Pipeline start time |
| completed_at | datetime | Pipeline completion time |
| total_duration_sec | float | Total elapsed time in seconds |
| stages | dict[str, StageReport] | Per-stage statistics keyed by stage name |

**StageReport** (nested):

| Field | Type | Description |
|-------|------|-------------|
| status | str | Stage completion status |
| samples | int | Total samples in this stage |
| errors | int | Error count |
| duration_sec | float | Stage duration in seconds |
| skipped | int | Samples skipped due to existing checkpoint |

**Validation Rules**:
- `total_duration_sec` must equal `completed_at - started_at`
- `stages` must contain exactly the stages that were executed

---

### 6. PipelineConfig Extension (OrchestrationConfig)

New configuration section for orchestration behavior.

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| log_dir | str | `logs` | Directory for pipeline log files |
| report_path | str | `pipeline_report.json` | Path for the summary report |
| progress_interval | int | `100` | Log progress every N samples |
| force_rerun | bool | `false` | If true, ignore checkpoints and re-run all stages |

**Relationships**: Part of PipelineConfig (composition). Added alongside existing ExportConfig, GPUConfig, etc.

**Validation Rules**:
- `log_dir` must be non-empty
- `progress_interval` must be >= 1
- `report_path` must end in `.json`

---

## State Transitions

### PipelineRun

```
[created] → running → completed
                   → failed
                   → partial (some stages skipped/failed)
```

### StageExecution

```
pending → running → completed
                 → failed
pending → skipped (if already complete and force_rerun=false)
running → skipped (if checkpoint indicates completion mid-stage)
```
