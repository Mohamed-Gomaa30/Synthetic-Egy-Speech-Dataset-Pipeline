# CLI Contract: run_pipeline.py

The pipeline's public interface is a command-line entry point. This document defines the CLI contract.

---

## Command Syntax

```
python run_pipeline.py [OPTIONS]
```

## Options

| Flag | Type | Default | Description |
|------|------|---------|-------------|
| `--config` | str | `config.yaml` | Path to the pipeline configuration file |
| `--stage` | str | (all stages) | Run a single stage. Valid values: `prompts`, `tts_eval`, `export` |
| `--output-dir` | str | (from config) | Override the output directory for data artifacts |
| `--log-dir` | str | (from config) | Override the log directory |
| `--force` | flag | false | Ignore checkpoints and re-run all stages from scratch |
| `--help` | flag | — | Display usage information and exit |

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Pipeline completed successfully |
| 1 | Pipeline failed due to an error |
| 2 | Invalid CLI arguments (e.g., unknown stage name) |

## Output

### Standard Output
- Progress messages (stage start, completion, sample counts)
- Final summary table upon completion

### Standard Error
- Warning messages (corrupted files, concurrency warnings)
- Error messages (missing prerequisites, configuration errors)

### File Output
- `logs/pipeline.log` — structured JSONL log file (overwritten each run)
- `pipeline_report.json` — summary report with per-stage statistics

## Validation Rules

- `--stage` value must be one of: `prompts`, `tts_eval`, `export`
- Invalid stage name → error message listing valid values + exit code 2
- `--config` path must exist and be a valid YAML file
- `--output-dir` and `--log-dir` are created if they don't exist
