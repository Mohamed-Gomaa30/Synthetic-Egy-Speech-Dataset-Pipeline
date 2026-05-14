# Phase 5 Research: Orchestration, Logging & Documentation

**Branch**: `005-orchestration-logging-docs`
**Date**: 2026-05-12

---

## 1. CLI Framework for Pipeline Entry Point

### Decision: argparse (stdlib)

### Rationale

- The pipeline has a simple CLI surface: `--stage`, `--config`, `--output-dir`, `--log-dir`, `--force`
- No sub-commands, nested arguments, or shell completion needed
- argparse is in Python stdlib — zero new dependencies
- The project already uses no external CLI framework
- All prior phase scripts use basic argparse patterns (see `src/synthesis/run.py`)

### Alternatives Considered

| Framework | Pros | Cons | Verdict |
|-----------|------|------|---------|
| **argparse** (stdlib) | No dependencies, simple API, well-documented | Verbose for complex CLIs | **Selected** — simple surface fits |
| **click** | Decorator syntax, auto-help, shell completion | New dependency, overkill for 5 flags | Rejected — unnecessary dependency |
| **typer** | Type-annotated, modern | Requires click as transitive dep | Rejected — unnecessary dependency |
| **python-fire** | Auto-CLI from functions | Unpredictable help, not idiomatic | Rejected — poor fit for production |

---

## 2. Structured Logging Format

### Decision: JSON-lines (one JSON object per line)

### Rationale

- Machine-parseable by default (jq, grep, monitoring tools)
- Each entry is self-contained — no parser state needed
- Consistent with the project's use of JSONL for all other data files (prompts.jsonl, manifest.jsonl, quality.jsonl)
- Standard library `logging` + custom `json.JsonFormatter` keeps it dependency-free
- Fresh log per run (per clarification Q3) — overwrites on each invocation

### Alternatives Considered

| Format | Pros | Cons | Verdict |
|--------|------|------|---------|
| **JSONL** | Parseable, consistent with project, line-oriented | Slightly larger than CSV | **Selected** |
| **CSV** | Compact, spreadsheet-friendly | Schema rigidity, escaping issues | Rejected |
| **syslog format** | Standard, tool support | Not structured enough, hard to extend | Rejected |
| **YAML** | Human-readable | Multi-line, not streamable | Rejected |

### Log Entry Schema

```json
{
  "timestamp": "2026-05-12T14:30:00.123Z",
  "stage": "synthesis",
  "event": "stage_start",
  "level": "INFO",
  "message": "Starting synthesis with model chatterbox_egyptian",
  "details": {}
}
```

Event types: `pipeline_start`, `stage_start`, `stage_progress`, `stage_complete`, `stage_error`, `pipeline_complete`, `corruption_detected`, `concurrency_warning`

---

## 3. Checkpointing & Resumability Strategy

### Decision: File-based checkpoint via existing JSONL artifacts

### Rationale

- Phases already write JSONL incrementally (manifest.jsonl, quality.jsonl, prompts.jsonl)
- Resumability is achieved by scanning existing files for completed (id, model) pairs
- No new checkpoint file format or database needed
- Consistent with Phase 2+3 approach: `load_existing_manifest_pairs()`, `load_existing_quality_pairs()`
- Corrupted JSONL detected by parse failure → re-generate from scratch (per clarification Q1)

### Alternatives Considered

| Strategy | Pros | Cons | Verdict |
|----------|------|------|---------|
| **Existing JSONL scan** | No new files, consistent with phases, simple | Must parse JSONL on startup | **Selected** |
| **Separate checkpoint.json** | Explicit state, fast load | New file format, dual-write consistency risk | Rejected |
| **SQLite state DB** | Fast queries, transactional | New dependency, overkill | Rejected |
| **Lock files** | Concurrent protection | Adds complexity, not needed per clarification Q2 | Rejected |

---

## 4. Corrupted JSONL Detection

### Decision: Line-by-line JSON parse on startup with full-file re-generation

### Rationale

- Each intermediate JSONL file is scanned line-by-line during checkpoint loading
- Lines that fail JSON parse mark the file as corrupted
- Per clarification Q1: re-generate the entire file from scratch rather than partial repair
- This is safe because all JSONL files are derived from reproducible sources (HF dataset, TTS models)
- The re-generation is logged as a `corruption_detected` event

### Detection Method

1. Open JSONL file, attempt `json.loads()` on each line
2. If any line fails: mark file as corrupted
3. Delete the corrupted file
4. Re-run the stage that produces it from scratch
5. Log the corruption event with file path and line number

---

## 5. README Documentation Structure

### Decision: Multi-section README with Mermaid architecture diagram

### Rationale

- Mermaid diagrams render on GitHub natively — no external tooling needed
- Single README.md at project root is the standard entry point
- 8 required rationale topics (SC-008) mapped to dedicated sections
- Setup instructions must enable a new user to run the pipeline without help (SC-005)

### Required Sections

1. Overview & Architecture (with Mermaid diagram)
2. Design Rationale (8 topics as sub-sections)
3. Egyptian Dialect Decisions
4. Quick Start (prerequisites, install, configure, run)
5. Configuration Reference
6. Stage Reference (each stage's inputs, outputs, CLI name)
7. Output Formats (file schemas with examples)
8. Resumability & Checkpointing
9. Testing
10. Troubleshooting

### Alternatives Considered

| Approach | Pros | Cons | Verdict |
|----------|------|------|---------|
| **Single README + Mermaid** | GitHub-native, one file, self-contained | Long file | **Selected** |
| **Multi-file docs/** | Modular | Extra navigation, more maintenance | Rejected |
| **MkDocs/Sphinx site** | Professional, searchable | Build toolchain, hosting | Rejected — overkill |
| **README + wiki** | Separates concerns | Wiki not in repo, drifts from code | Rejected |

---

## 6. Testing Framework & Strategy

### Decision: pytest with fixture-based mocking, GPU-optional integration test

### Rationale

- pytest is already in requirements.txt and used across the project
- Unit tests: mock file I/O and model loading — no GPU needed
- Integration test: tiny dataset (5 prompts) — GPU required for TTS/ASR but configurable
- Integration test skips gracefully if GPU unavailable (pytest marker)
- Target: >90% coverage for new `src/pipeline/` module

### Test Categories

| Category | Scope | GPU Required | Count Estimate |
|----------|-------|-------------|----------------|
| Unit: config validation | schema.py, validator.py | No | ~5 |
| Unit: stage ordering | pipeline.py | No | ~4 |
| Unit: JSONL corruption detection | checkpoint.py | No | ~3 |
| Unit: summary report | reporter.py | No | ~3 |
| Unit: log formatting | logging_config.py | No | ~2 |
| Integration: full pipeline | run_pipeline.py | Yes | ~2 |
| Integration: single stage | run_pipeline.py --stage | Yes | ~2 |
| Integration: resumability | partial output → re-run | Yes | ~1 |

---

## 7. Summary Report Format

### Decision: JSON file (`pipeline_report.json`) + console table

### Rationale

- JSON for machine-parseability (consistent with project's JSONL pattern)
- Console table (pretty-printed) for immediate human feedback
- Per-stage statistics: samples processed, errors, duration, skip count
- Pipeline-level: total duration, overall status, stage completion order

### Report Schema

```json
{
  "pipeline_status": "completed",
  "started_at": "2026-05-12T14:30:00Z",
  "completed_at": "2026-05-12T17:45:00Z",
  "total_duration_sec": 11700,
  "stages": {
    "prompts": { "status": "completed", "samples": 1000, "errors": 0, "duration_sec": 30, "skipped": 0 },
    "tts_eval": { "status": "completed", "samples": 4000, "errors": 12, "duration_sec": 10800, "skipped": 2800 },
    "export": { "status": "completed", "samples": 1000, "errors": 0, "duration_sec": 8, "skipped": 0 }
  }
}
```

---

## 8. Stage Dependency Graph

### Decision: Explicit dependency map validated at startup

### Rationale

- Each stage declares its input file prerequisites
- Before executing a stage, the orchestrator verifies all prerequisite files exist and are valid
- Missing prerequisites → clear error message listing which files are needed and which stages produce them
- This supports FR-004 (validate prerequisites) and FR-003 (single stage execution)

### Stage Dependency Map

```
prompts → (no prerequisites; reads config + HF dataset)
tts_eval → requires: data/prompts.jsonl
export   → requires: data/quality.jsonl, data/prompts.jsonl
```

Note: `tts_eval` is the combined Phase 2+3 (synthesis + quality assessment per model loop).
