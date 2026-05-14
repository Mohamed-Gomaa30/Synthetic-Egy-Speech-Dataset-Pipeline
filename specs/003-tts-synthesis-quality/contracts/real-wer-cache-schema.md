# Real WER Cache Schema Contract

**Feature**: 003-tts-synthesis-quality
**Date**: 2026-05-12

## Purpose

This contract defines the schema that `data/real_wer_cache.json` MUST satisfy. It caches ASR transcriptions of original human recordings so they are computed only once across all TTS model evaluations.

## File Contract

- **Location**: Project root, `data/` directory
- **Filename**: `real_wer_cache.json`
- **Format**: JSON object (single object, not JSONL)
- **Encoding**: UTF-8
- **Writing mode**: Full rewrite on update (not append-only)
- **Consumers**: Quality assessment step (same phase)

## Schema

```json
{
  "egy_0001": {
    "transcription": "عايز اروح البيت",
    "wer": 0.05,
    "cer": 0.02
  },
  "egy_0002": {
    "transcription": "الجو حلو النهارده",
    "wer": 0.08,
    "cer": 0.03
  }
}
```

### Top-Level Structure

- **Type**: JSON object (dictionary)
- **Keys**: prompt IDs (matching `prompts.jsonl` `id` format: `egy_` + 4-digit zero-padded integer)
- **Values**: cache entry objects

### Cache Entry Fields

#### transcription

- **Type**: string
- **Required**: yes
- **Meaning**: ASR transcription of the original human recording after normalisation (diacritics removed, alef variants unified, punctuation stripped, whitespace collapsed)

#### wer

- **Type**: float
- **Range**: 0.0–1.0
- **Required**: yes
- **Meaning**: WER of the original recording's ASR transcription vs. the reference text from `prompts.jsonl`

#### cer

- **Type**: float
- **Range**: 0.0–1.0
- **Required**: yes
- **Meaning**: CER of the original recording's ASR transcription vs. the reference text from `prompts.jsonl`

## Breaking Change Policy

A change is **breaking** if:
- The file format changes from a flat JSON object to another structure
- Entry field names change
- The file location changes

A change is **non-breaking** if:
- New prompt ID entries are added
- New optional fields are added to cache entries
