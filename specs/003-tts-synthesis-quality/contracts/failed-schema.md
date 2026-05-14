# Failed Synthesis Log Schema Contract

**Feature**: 003-tts-synthesis-quality
**Date**: 2026-05-12

## Purpose

This contract defines the schema that `data/failed.jsonl` MUST satisfy. It records synthesis attempts that exhausted all configured retries and failed, so the pipeline can continue without stalling.

## File Contract

- **Location**: Project root, `data/` directory
- **Filename**: `failed.jsonl`
- **Format**: JSON Lines (one JSON object per line, newline-delimited)
- **Encoding**: UTF-8
- **Writing mode**: Append-only
- **Consumers**: Pipeline operator (debugging), Phase 4 (exclusion from export)

## Entry Schema

```json
{
  "id": "egy_0042",
  "model": "egtts_v01",
  "error": "RuntimeError: CUDA out of memory",
  "timestamp": "2026-05-12T14:30:00Z"
}
```

### Field Contracts

#### id

- **Type**: string
- **Format**: `egy_` + 4-digit zero-padded integer
- **Required**: yes

#### model

- **Type**: string
- **Format**: TTS model name as configured in `config.yaml`
- **Required**: yes

#### error

- **Type**: string
- **Required**: yes
- **Meaning**: the error message from the final failed retry attempt

#### timestamp

- **Type**: string
- **Format**: ISO 8601 (e.g., `2026-05-12T14:30:00Z`)
- **Required**: yes
- **Meaning**: timestamp of the final failed retry

## Breaking Change Policy

A change is **breaking** if a required field is removed, renamed, or its type changes.
