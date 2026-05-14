# Quality JSONL Schema Contract

**Feature**: 003-tts-synthesis-quality
**Date**: 2026-05-12

## Purpose

This contract defines the schema that `data/quality.jsonl` MUST satisfy. It records the quality evaluation result for every `(prompt_id, model_name)` pair and is the primary input for Phase 4 (Training-Ready Export) best-selection logic.

## File Contract

- **Location**: Project root, `data/` directory
- **Filename**: `quality.jsonl`
- **Format**: JSON Lines (one JSON object per line, newline-delimited)
- **Encoding**: UTF-8
- **Writing mode**: Append-only (for resumability)
- **Consumers**: Phase 4 (Training-Ready Export)

## Entry Schema

```json
{
  "id": "egy_0001",
  "model": "chatterbox_egyptian",
  "synth_wer": 0.10,
  "synth_cer": 0.04,
  "real_wer": 0.05,
  "real_cer": 0.02,
  "wer_degradation": 0.05,
  "cer_degradation": 0.02,
  "real_transcription": "عايز اروح البيت",
  "synth_transcription": "عايز اروح البيت",
  "duration": 2.87,
  "silence_ratio": 0.01,
  "mos": 3.8,
  "mcd": 7.2,
  "accepted": true
}
```

### Field Contracts

#### id

- **Type**: string
- **Format**: `egy_` + 4-digit zero-padded integer
- **Required**: yes
- **Composite uniqueness**: yes — combined with `model`, no two entries may share the same `(id, model)` pair

#### model

- **Type**: string
- **Format**: TTS model name as configured in `config.yaml`
- **Required**: yes

#### synth_wer

- **Type**: float or null
- **Range**: 0.0–1.0
- **Required**: yes
- **Meaning**: word error rate of the ASR transcription of the synthetic audio vs. the reference text

#### synth_cer

- **Type**: float or null
- **Range**: 0.0–1.0
- **Required**: yes
- **Meaning**: character error rate of the ASR transcription of the synthetic audio vs. the reference text

#### real_wer

- **Type**: float or null
- **Required**: yes
- **Range**: 0.0–1.0 when present
- **Null condition**: original audio file is missing or corrupted

#### real_cer

- **Type**: float or null
- **Required**: yes
- **Range**: 0.0–1.0 when present
- **Null condition**: original audio file is missing or corrupted

#### wer_degradation

- **Type**: float or null
- **Required**: yes
- **Meaning**: `synth_wer - real_wer`
- **Null condition**: `real_wer` is null (missing original audio)

#### cer_degradation

- **Type**: float or null
- **Required**: yes
- **Meaning**: `synth_cer - real_cer`
- **Null condition**: `real_cer` is null (missing original audio)

#### real_transcription

- **Type**: string or null
- **Required**: yes
- **Source**: ASR transcription of the original human recording (after normalisation)
- **Null condition**: original audio file is missing or corrupted

#### synth_transcription

- **Type**: string or null
- **Required**: yes
- **Source**: ASR transcription of the synthetic audio (after normalisation)
- **Null condition**: ASR transcription failed

#### duration

- **Type**: float
- **Unit**: seconds
- **Required**: yes
- **Precision**: 2 decimal places

#### silence_ratio

- **Type**: float
- **Range**: 0.0–1.0
- **Required**: yes
- **Meaning**: proportion of the audio that is silent or near-silent

#### mos

- **Type**: float or null
- **Range**: 1.0–5.0 when present
- **Required**: yes
- **Meaning**: estimated Mean Opinion Score (supplementary, not used in acceptance logic)
- **Null condition**: predictor model unavailable and heuristic computation failed

#### mcd

- **Type**: float or null
- **Unit**: dB
- **Required**: yes
- **Meaning**: Mel Cepstral Distortion vs. original recording (supplementary, not used in acceptance logic)
- **Null condition**: original audio unavailable or MCD computation failed

#### accepted

- **Type**: boolean
- **Required**: yes
- **Derivation**: true if and only if ALL enabled quality checks pass; false otherwise

## Acceptance Logic Contract

A sample is `accepted: true` when **all** of the following hold:

| Check | Condition | Config field | When disabled |
|-------|-----------|-------------|---------------|
| Absolute WER | `synth_wer ≤ max_absolute_wer` | `quality.max_absolute_wer` | If `require_wer_check` is false, skip |
| WER degradation | `wer_degradation ≤ max_wer_degradation` (or null) | `quality.max_wer_degradation` | If `require_degradation_check` is false, skip |
| Duration | `min_duration_sec ≤ duration ≤ max_duration_sec` | `quality.min_duration_sec`, `quality.max_duration_sec` | If `require_duration_check` is false, skip |
| Silence | `silence_ratio ≤ max_silence_ratio` | `quality.max_silence_ratio` | If `require_silence_check` is false, skip |

When `wer_degradation` is null (missing original audio), the degradation check is automatically skipped regardless of `require_degradation_check`.

## Breaking Change Policy

A change is **breaking** if any of the following:
- A required field is removed or renamed
- A field's type changes
- The `(id, model)` composite key format changes
- The acceptance logic conditions change in a way that alters the meaning of `accepted`
- The JSONL file location changes

A change is **non-breaking** if:
- A new optional field is added
- Additional entries are appended (resumability)
- The ranges or thresholds for MOS/MCD change (supplementary metrics)
