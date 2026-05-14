# Log Entry Contract: pipeline.log

The pipeline log file uses JSONL format (one JSON object per line). This document defines the log entry schema.

---

## File Behavior

- **Path**: `{log_dir}/pipeline.log` (default: `logs/pipeline.log`)
- **Write mode**: Overwrite on each new pipeline run (fresh log per run)
- **Encoding**: UTF-8
- **Append**: Each event is appended as a single line immediately when it occurs

---

## Entry Schema

```json
{
  "timestamp": "2026-05-12T14:30:00.123Z",
  "stage": "synthesis",
  "event": "stage_start",
  "level": "INFO",
  "message": "Starting synthesis with model chatterbox_egyptian",
  "details": {
    "model": "chatterbox_egyptian",
    "total_prompts": 1000
  }
}
```

## Field Definitions

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| timestamp | string | Yes | ISO 8601 UTC timestamp with millisecond precision |
| stage | string or null | Yes | Stage name (`prompts`, `tts_eval`, `export`) or null for pipeline-level events |
| event | string | Yes | Event type identifier (see enum below) |
| level | string | Yes | Severity: `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| message | string | Yes | Human-readable description of the event |
| details | object | No | Arbitrary key-value pairs providing additional context |

## Event Type Enum

| Event | Level (typical) | Description |
|-------|-----------------|-------------|
| `pipeline_start` | INFO | Pipeline begins execution |
| `config_validated` | INFO | Configuration file validated successfully |
| `stage_start` | INFO | A stage begins processing |
| `stage_progress` | INFO | Periodic progress update |
| `stage_complete` | INFO | A stage finishes successfully |
| `stage_error` | ERROR | An error occurred within a stage |
| `pipeline_complete` | INFO | Pipeline finishes |
| `corruption_detected` | WARNING | Corrupted JSONL file detected |
| `concurrency_warning` | WARNING | Potential concurrent pipeline run detected |
| `prerequisite_missing` | ERROR | Required input file not found |

## Progress Event Details

`stage_progress` events include:

```json
{
  "details": {
    "completed": 100,
    "total": 1000,
    "percentage": 10.0
  }
}
```

## Error Event Details

`stage_error` events include:

```json
{
  "details": {
    "sample_id": "egy_0042",
    "model": "lahgtna",
    "error_type": "RuntimeError",
    "error_message": "CUDA out of memory"
  }
}
```
