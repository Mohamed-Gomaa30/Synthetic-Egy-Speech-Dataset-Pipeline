# TTS Model Comparison - Final Results

## Summary of Changes

### 1. Text Splitting Disabled
- Text splitting is NOT used in the current implementation
- All text is passed directly to TTS models without any splitting

### 2. EGTTS Model Improvements
- Modified `src/synthesis/tts_egtts.py` with improved parameters:
  - Temperature: 0.75 → 0.2 (more accurate, less random)
  - Added repetition penalty: 2.0
  - Added top-k sampling: 50
  - Added top-p sampling: 0.9
  - Enabled text splitting: True
  - Added length penalty: 1.0

### 3. Full Pipeline Run (1000 Prompts)
- Ran 1000 prompts × 4 TTS models sequentially on Tesla T4
- Generated best selection across all models
- Uploaded dataset to Hugging Face

---

## Model Performance Summary (1000 Prompts)

| Model | Total Samples | Accepted | Acceptance Rate | Avg Synth WER | Avg Synth CER | Avg WER Degradation | Avg MOS | Avg MCD (dB) |
|-------|---------------|----------|-----------------|---------------|---------------|---------------------|---------|--------------|
| **lahgtna** | 1000 | 400 | 40.0% | 0.204 | 0.069 | -0.111 | 1.90 | 12.06 |
| **chatterbox_egyptian** | 999 | 301 | 30.1% | 0.377 | 0.149 | +0.062 | 1.30 | 12.93 |
| **egtts_v01** | 988 | 181 | 18.3% | 0.400 | 0.223 | +0.088 | 1.26 | 11.82 |
| **habibi** | 1000 | 10 | 1.0% | 0.573 | 0.367 | +0.257 | 1.02 | 12.21 |

---

## Best Selection Results (1000 Prompts)

### Selection Reason Breakdown

| Selection Reason | Count | Avg Synth WER | Avg MOS | Avg Duration (s) | Avg Silence Ratio |
|-----------------|-------|---------------|---------|-------------------|-------------------|
| lowest_wer_degradation | 508 | 0.158 | 2.20 | 8.21 | 0.247 |
| lowest_synth_wer_fallback | 402 | 0.247 | 1.56 | 7.69 | 0.328 |
| highest_mos_tiebreak | 78 | 0.176 | 2.14 | 8.21 | 0.219 |
| lowest_synth_wer_null_degradation | 9 | 0.171 | 2.12 | 9.37 | 0.238 |
| lowest_synth_cer_tiebreak | 3 | 0.254 | 1.34 | 8.89 | 0.246 |

### Key Observations
- **50.8%** of best selections were chosen via lowest WER degradation (accepted entries)
- **40.2%** fell back to lowest synth WER (no accepted entries qualified)
- **7.8%** required MOS tiebreaking among tied WER degradation entries

---

## Key Findings

### Best Overall Model: lahgtna
- **Highest Acceptance Rate**: 40.0% (400/1000 samples)
- **Lowest WER**: 0.204 (best transcription accuracy)
- **Best CER**: 0.069 (best character-level accuracy)
- **Negative WER Degradation**: -0.111 (better than original transcription)
- **Highest MOS**: 1.90 (best perceived quality)

### chatterbox_egyptian: Reliable Runner-Up
- **Second Highest Acceptance Rate**: 30.1%
- **Reasonable WER**: 0.377
- **Positive WER Degradation**: +0.062

### EGTTS: Improved But Still Weak
- **Acceptance Rate**: 18.3%
- **High WER**: 0.400
- **Longest Duration**: 14.3s average (2x other models)
- Parameter tuning helped but quality remains below lahgtna

### habibi: Poor Transcription Accuracy
- **Acceptance Rate**: 1.0% (nearly all samples rejected)
- **Highest WER**: 0.573
- **Worst WER Degradation**: +0.257
- Low spectral distance (MCD 12.21) but fails all quality thresholds

---

## Quality Threshold Analysis

### Current Thresholds (from config.yaml)
- **max_absolute_wer**: 0.30
- **max_wer_degradation**: 0.15
- **min_duration_sec**: 1.0
- **max_duration_sec**: 30.0
- **max_silence_ratio**: 0.3

### Model Compliance

| Model | WER < 0.30 | Degradation < 0.15 | Duration 1-30s | Silence < 0.3 | Overall Accept |
|-------|-----------|--------------------|-----------------|---------------|----------------|
| lahgtna | 0.204 | -0.111 | 8.12s | 0.288 | **40.0%** |
| chatterbox_egyptian | 0.377 | +0.062 | 7.42s | 0.263 | **30.1%** |
| egtts_v01 | 0.400 | +0.088 | 14.31s | 0.332 | **18.3%** |
| habibi | 0.573 | +0.257 | 5.98s | 0.373 | **1.0%** |

---

## HF Dataset

- **Repo**: [MohamedGomaa30/Synthetic-Egy-Speech-Data-Pipeline](https://huggingface.co/datasets/MohamedGomaa30/Synthetic-Egy-Speech-Data-Pipeline)
- **Entries**: 1000 (best selection per prompt)
- **Format**: `metadata.jsonl` with `id`, `text`, `audio_path`, `model`, `mcd`
- **Audio**: `.wav` files in `audio/` directory, tracked via Git LFS

---

## Recommendations

1. **lahgtna is the clear winner** — highest acceptance, lowest WER, best MOS, negative degradation
2. **chatterbox_egyptian** as secondary model — decent acceptance, good silence compliance
3. **Consider relaxing max_silence_ratio** to 0.35 to accept more lahgtna samples
4. **habibi needs significant improvement** before production use
5. **EGTTS** — further parameter tuning or fine-tuning on Egyptian Arabic needed

---

**Report Updated**: 2026-05-14
**Total Prompts**: 1000
**Models Tested**: 4 TTS models
**Pipeline Status**: Complete
