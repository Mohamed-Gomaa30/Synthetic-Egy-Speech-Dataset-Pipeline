# Manifest JSONL Schema Contract

**Feature**: 003-tts-synthesis-quality
**Date**: 2026-05-12

## Purpose

This contract defines the schema that `data/manifest.jsonl` MUST satisfy. It records every successful TTS synthesis and is consumed by the quality assessment step within this phase, and by Phase 4 (Training-Ready Export).

## File Contract

- **Location**: Project root, `data/` directory
- **Filename**: `manifest.jsonl`
- **Format**: JSON Lines (one JSON object per line, newline-delimited)
- **Encoding**: UTF-8
- **Writing mode**: Append-only (for resumability)
- **Consumers**: Quality assessment step (same phase), Phase 4 (Training-Ready Export)

## Entry Schema

```json
{
  "id": "egy_0001",
  "model": "chatterbox_egyptian",
  "audio_path": "audio/egy_0001_chatterbox_egyptian.wav",
  "duration": 2.87,
  "text": "عايز أروح البيت",
  "synthesis_time": 1.23
}
```

### Field Contracts

#### id

- **Type**: string
- **Format**: `egy_` + 4-digit zero-padded integer (matches `prompts.jsonl` entry)
- **Required**: yes
- **Composite uniqueness**: yes — combined with `model`, no two entries may share the same `(id, model)` pair

#### model

- **Type**: string
- **Format**: TTS model name as configured in `config.yaml` (e.g., `chatterbox_egyptian`, `lahgtna`)
- **Required**: yes

#### audio_path

- **Type**: string
- **Format**: relative file path from project root (e.g., `audio/egy_0001_chatterbox_egyptian.wav`)
- **Required**: yes
- **File must exist**: the WAV file at this path must exist on disk after synthesis

#### duration

- **Type**: float
- **Unit**: seconds
- **Required**: yes
- **Precision**: 2 decimal places

#### text

- **Type**: string
- **Required**: yes
- **Source**: the `text` field from the corresponding `prompts.jsonl` entry (normalised, not re-normalised)

#### synthesis_time

- **Type**: float
- **Unit**: seconds
- **Required**: yes
- **Precision**: 2 decimal places
- **Meaning**: wall-clock time taken to synthesise this single utterance (excluding model loading)

## Breaking Change Policy

A change is **breaking** if any of the following:
- A required field is removed or renamed
- A field's type changes
- The `(id, model)` composite key format changes
- The JSONL file location changes

A change is **non-breaking** if:
- A new optional field is added
- Additional entries are appended (resumability)
