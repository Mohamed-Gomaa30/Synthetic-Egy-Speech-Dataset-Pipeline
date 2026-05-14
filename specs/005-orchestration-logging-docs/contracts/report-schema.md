# Report Contract: pipeline_report.json

The pipeline summary report produced upon completion. This document defines the report schema.

---

## File Behavior

- **Path**: `{output_dir}/pipeline_report.json` (default: `data/pipeline_report.json`)
- **Write mode**: Overwrite on each pipeline run
- **Encoding**: UTF-8
- **Format**: Pretty-printed JSON

---

## Schema

```json
{
  "pipeline_status": "completed",
  "started_at": "2026-05-12T14:30:00Z",
  "completed_at": "2026-05-12T17:45:00Z",
  "total_duration_sec": 11700.5,
  "stages": {
    "prompts": {
      "status": "completed",
      "samples": 1000,
      "errors": 0,
      "duration_sec": 30.2,
      "skipped": 0
    },
    "tts_eval": {
      "status": "completed",
      "samples": 4000,
      "errors": 12,
      "duration_sec": 10800.1,
      "skipped": 2800
    },
    "export": {
      "status": "completed",
      "samples": 1000,
      "errors": 0,
      "duration_sec": 8.3,
      "skipped": 0
    }
  }
}
```

## Field Definitions

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| pipeline_status | string | Yes | One of: `completed`, `failed`, `partial` |
| started_at | string | Yes | ISO 8601 UTC timestamp of pipeline start |
| completed_at | string or null | Yes | ISO 8601 UTC timestamp of pipeline end; null if failed mid-run |
| total_duration_sec | float | Yes | Total elapsed wall-clock time in seconds |
| stages | object | Yes | Keyed by stage name, each value is a StageReport |

## StageReport Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| status | string | Yes | One of: `completed`, `failed`, `skipped` |
| samples | integer | Yes | Total number of work items processed (excluding skipped) |
| errors | integer | Yes | Number of errors encountered |
| duration_sec | float | Yes | Wall-clock duration of this stage in seconds |
| skipped | integer | Yes | Number of work items skipped due to existing checkpoint |

## Validation Rules

- `pipeline_status` must be `completed` only if all stages have `status: completed`
- `pipeline_status` must be `failed` if any stage has `status: failed`
- `pipeline_status` must be `partial` if some stages were skipped
- `total_duration_sec` must approximately equal `completed_at - started_at`
- Only stages that were requested to run appear in `stages`
