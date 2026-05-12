# Prompts JSONL Schema Contract

**Feature**: 002-prompt-extraction
**Date**: 2026-05-12

## Purpose

This contract defines the schema that `data/prompts.jsonl` MUST satisfy. All downstream phases (Phase 2: TTS Synthesis, Phase 3: Quality Assessment) depend on this contract. Any breaking change requires updating all consumers.

## File Contract

- **Location**: Project root, `data/` directory
- **Filename**: `prompts.jsonl`
- **Format**: JSON Lines (one JSON object per line, newline-delimited)
- **Encoding**: UTF-8
- **Writing mode**: Append-only (for resumability)
- **Consumers**: Phase 2 (TTS Synthesis), Phase 3 (Quality Assessment)

## Entry Schema

Each line MUST be a valid JSON object with exactly these fields:

```json
{
  "id": "egy_0001",
  "text": "عايز أروح البيت",
  "original_audio_path": "audio/originals/egy_0001.wav"
}
```

### Field Contracts

#### id

- **Type**: string
- **Format**: `egy_` + 4-digit zero-padded integer (e.g., `egy_0001`, `egy_0010`, `egy_1000`)
- **Required**: yes
- **Unique**: yes — no two entries may share the same `id`
- **Deterministic**: derived from the dataset row index (1-based, zero-padded to 4 digits)

#### text

- **Type**: string
- **Required**: yes
- **Non-empty**: yes
- **Normalisation applied**: diacritics (tashkeel) stripped, consecutive spaces collapsed to one, leading/trailing whitespace stripped
- **Preserved**: alef variants (أ, إ, ا), code-switching, spelling variations
- **Minimum content**: at least 2 Arabic letters (U+0600–U+06FF) after normalisation
- **Consumer guarantee**: Phase 2 uses `text` as the TTS synthesis input. Phase 3 uses `text` as the reference for WER computation (with further normalisation applied at that stage).

#### original_audio_path

- **Type**: string
- **Format**: relative file path from project root (e.g., `audio/originals/egy_0001.wav`)
- **Required**: yes
- **File must exist**: the WAV file at this path must exist on disk after extraction
- **Consumer guarantee**: Phase 3 reads this file for ASR transcription (real WER baseline) and MCD computation (spectral comparison with synthetic audio).

## Audio File Contract

### Directory Structure

```
audio/
└── originals/
    ├── egy_0001.wav
    ├── egy_0002.wav
    └── ...
```

### File Format

- **Format**: WAV (uncompressed PCM)
- **Sampling rate**: preserved from source dataset (typically 16 kHz)
- **Channels**: preserved from source (typically mono)
- **Bit depth**: preserved from source (typically 16-bit or 32-bit float)
- **Filename pattern**: `{id}.wav` where `id` matches the corresponding `prompts.jsonl` entry

## Breaking Change Policy

A change is **breaking** if any of the following:
- A required field is removed or renamed
- A field's type changes
- The `id` format changes
- The `original_audio_path` pattern changes
- The JSONL file location changes

A change is **non-breaking** if:
- A new optional field is added
- The audio format details change (sampling rate, bit depth) — downstream consumers must handle this
- Additional entries are appended (resumability)

## Example: Complete Entry

```json
{"id": "egy_0001", "text": "عايز أروح البيت", "original_audio_path": "audio/originals/egy_0001.wav"}
{"id": "egy_0002", "text": "الجو حلو النهارده", "original_audio_path": "audio/originals/egy_0002.wav"}
{"id": "egy_0003", "text": "ممكن أعمل اكاونت في الـ bank ده", "original_audio_path": "audio/originals/egy_0003.wav"}
```

Note the third entry contains code-switching ("bank") which is preserved as-is.
