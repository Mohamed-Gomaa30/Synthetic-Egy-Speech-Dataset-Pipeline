# Feature Specification: Phase 2+3 — TTS Synthesis & Quality Assessment

**Feature Branch**: `003-tts-synthesis-quality`
**Created**: 2026-05-12
**Status**: Draft
**Input**: PLAN.md Phase 2+3 sections (Multi-TTS Synthesis + Ground-Truth-Aware Quality Assessment)
**Depends on**: Phase 0 — Configuration & Environment (`config.yaml`), Phase 1 — Prompt Extraction (`data/prompts.jsonl`, `audio/originals/`)

## Overview

For each configured TTS model, synthesise speech from every prompt in `data/prompts.jsonl`, then immediately evaluate the synthetic audio against the original human recording using an Egyptian Arabic ASR model. Compute word error rate (WER) degradation, character error rate (CER), duration, silence ratio, and supplementary metrics (MOS estimate, MCD). Automatically accept or reject each sample based on configurable quality thresholds. Process one TTS model at a time to stay within GPU memory limits, unloading each model before loading the next.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Synthesise Speech from Prompts (Priority: P1)

A pipeline operator wants each configured TTS model to generate a spoken audio file for every prompt text so that the pipeline produces a diverse set of synthetic Egyptian Arabic speech samples for downstream training data selection.

**Why this priority**: Without synthesised audio, there is nothing to evaluate or export. This is the core producer of the pipeline — all other stories in this phase depend on synthesis output existing.

**Independent Test**: Can be tested by providing a small `prompts.jsonl` (3 entries) and a single TTS model configuration, then verifying that WAV files are produced in the expected output directory with the expected naming convention, and that each entry is logged to `manifest.jsonl`.

**Acceptance Scenarios**:

1. **Given** `prompts.jsonl` contains N entries and the configuration specifies one TTS model, **When** the synthesis phase runs, **Then** exactly N WAV files are produced in the audio output directory, one per prompt, and `data/manifest.jsonl` contains N entries with fields `id`, `model`, `audio_path`, `duration`, `text`, `synthesis_time`
2. **Given** the configuration specifies four TTS models, **When** the phase runs, **Then** each model is loaded one at a time, all prompts are synthesised for that model, then the model is unloaded before the next one loads
3. **Given** a prompt text exceeds the model's maximum token limit, **When** synthesis is attempted, **Then** the text is split at sentence-ending punctuation and each fragment is synthesised separately, with the resulting audio concatenated
4. **Given** a synthesis attempt fails, **When** the configured retry count has not been exhausted, **Then** the system retries the same prompt up to the configured number of retries before logging the failure to `data/failed.jsonl`

---

### User Story 2 - Automatically Assess Synthesis Quality (Priority: P2)

A pipeline operator wants every synthesised audio file to be automatically evaluated against quality thresholds so that only genuinely useful synthetic samples are accepted into the final dataset, without any manual listening or review.

**Why this priority**: Quality assessment is the gate that ensures training data integrity. Without it, poor synthetic samples (mispronunciations, excessive silence, garbled speech) would pollute the training dataset and harm the downstream STT model.

**Independent Test**: Can be tested by providing pre-generated synthetic audio files (from US1) alongside original human recordings, running the quality assessment, and verifying that `data/quality.jsonl` contains the correct WER, CER, duration, silence ratio, and acceptance status for each prompt-model pair.

**Acceptance Scenarios**:

1. **Given** a synthesised audio file and its corresponding original human recording exist, **When** quality assessment runs, **Then** the ASR model transcribes both audios, WER/CER are computed against the reference text, and `wer_degradation = synth_wer - real_wer` is calculated
2. **Given** a synthetic sample where `synth_wer ≤ max_absolute_wer`, `wer_degradation ≤ max_wer_degradation`, `duration` is within bounds, and `silence_ratio ≤ max_silence_ratio`, **When** the acceptance logic evaluates it, **Then** the sample is marked `accepted: true` in `quality.jsonl`
3. **Given** a synthetic sample where any single quality threshold is violated, **When** the acceptance logic evaluates it, **Then** the sample is marked `accepted: false` in `quality.jsonl`
4. **Given** the original human recording for a prompt is missing, **When** quality assessment runs for that prompt, **Then** `real_wer` and degradation are set to null, and the sample is judged solely on `synth_wer` and acoustic features

---

### User Story 3 - Cache Real Audio Baseline Transcriptions (Priority: P3)

A pipeline operator wants the ASR transcription of each original human recording to be computed only once across all TTS models so that expensive ASR inference is not repeated unnecessarily.

**Why this priority**: Without caching, the same original recording would be transcribed 4 times (once per TTS model), wasting 75% of ASR compute on redundant work. This is an efficiency optimisation that directly reduces pipeline runtime.

**Independent Test**: Can be tested by running quality assessment for two TTS models on the same prompts and verifying that the original audio transcription is computed only once (the second run reads from cache).

**Acceptance Scenarios**:

1. **Given** quality assessment runs for the first TTS model, **When** an original recording is transcribed, **Then** the transcription is stored in `data/real_wer_cache.json` keyed by prompt ID
2. **Given** `real_wer_cache.json` already contains a transcription for a prompt ID, **When** quality assessment for a subsequent TTS model processes that prompt, **Then** the cached transcription is used instead of re-running ASR on the original recording
3. **Given** the cache file exists from a previous pipeline run, **When** the phase is re-started, **Then** all cached transcriptions are loaded and used without re-computation

---

### User Story 4 - Resume Synthesis and Evaluation (Priority: P4)

A pipeline operator wants the synthesis-evaluation loop to be resumable so that if the pipeline is interrupted (GPU out-of-memory, network failure, power loss), re-running picks up where it left off without repeating already-completed work.

**Why this priority**: With 4 models × ~1000 prompts = ~4000 synthesis+evaluation cycles, the pipeline runs for hours. Interruptions are likely on shared GPU infrastructure. Resumability prevents wasted compute and time.

**Independent Test**: Can be tested by running synthesis for 2 prompts per model, interrupting, then re-running and verifying that only the remaining prompts are processed and no duplicate entries appear in output files.

**Acceptance Scenarios**:

1. **Given** `manifest.jsonl` already contains entries for some `(id, model)` pairs, **When** the synthesis phase is re-run, **Then** those pairs are skipped and only missing pairs are synthesised
2. **Given** `quality.jsonl` already contains entries for some `(id, model)` pairs, **When** the quality assessment phase is re-run, **Then** those pairs are skipped and only missing pairs are evaluated
3. **Given** a WAV file already exists for a `(prompt_id, model_name)` pair, **When** synthesis is attempted for that pair, **Then** synthesis is skipped and the existing file is used (caching)

---

### User Story 5 - Manage GPU Memory Within T4 16GB Limits (Priority: P5)

A pipeline operator wants the pipeline to run reliably on an NVIDIA T4 16GB GPU without out-of-memory errors, so that the entire synthesis and evaluation process completes without manual intervention.

**Why this priority**: The T4 16GB is the target hardware. Without memory management, loading multiple large models simultaneously would cause OOM crashes, making the pipeline unusable on the designated platform.

**Independent Test**: Can be tested by monitoring GPU memory usage during a full pipeline run with all four TTS models and verifying that peak memory stays below the configured `max_memory_gb` threshold.

**Acceptance Scenarios**:

1. **Given** four TTS models are configured, **When** the pipeline runs, **Then** only one TTS model is loaded into GPU memory at a time; each model is fully unloaded before the next one loads
2. **Given** the GPU device is configured but unavailable, **When** the pipeline starts, **Then** the system falls back to CPU synthesis (slower but functional)
3. **Given** an out-of-memory error occurs during synthesis, **When** `auto_batch_size` is enabled, **Then** the system reduces batch size and retries; if OOM persists, it falls back to CPU

---

### Edge Cases

- What happens if a TTS model fails to load from Hugging Face (invalid model ID, network error, authentication failure)?
- What happens if a synthesised WAV file is silent (all zeros) or extremely short (sub-second)?
- What happens if the ASR model produces an empty transcription for a synthetic audio file?
- What happens if two TTS models produce identical output for the same prompt?
- What happens if the original audio file referenced in `prompts.jsonl` does not exist on disk?
- What happens if `prompts.jsonl` is empty (no prompts to synthesise)?
- What happens if the `data/` directory already contains partial results from a different configuration (e.g., different quality thresholds)?
- What happens if a prompt text contains only non-Arabic characters (e.g., English code-switching with no Arabic)?
- What happens if audio duration exceeds `max_duration_sec` or falls below `min_duration_sec`?
- What happens if the `real_wer_cache.json` file is corrupted or contains entries for a different dataset?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST load each configured TTS model one at a time, synthesise speech for all prompts using that model, then unload the model before loading the next one
- **FR-002**: The system MUST produce one WAV file per `(prompt_id, model_name)` pair, saved with the naming convention `{id}_{model_name}.wav` in the audio output directory
- **FR-003**: The system MUST append one entry per successful synthesis to `data/manifest.jsonl` with fields: `id`, `model`, `audio_path`, `duration`, `text`, `synthesis_time`
- **FR-004**: The system MUST log failed synthesis attempts (after all retries are exhausted) to `data/failed.jsonl` with fields: `id`, `model`, `error`, `timestamp`
- **FR-005**: The system MUST retry failed synthesis attempts up to the configured number of retries before logging the failure
- **FR-006**: The system MUST skip synthesis for any `(prompt_id, model_name)` pair whose entry already exists in `manifest.jsonl` (resumability)
- **FR-007**: The system MUST skip synthesis if the output WAV file already exists on disk (caching)
- **FR-008**: The system MUST split prompt texts that exceed the configured `max_tokens` limit at sentence-ending punctuation and synthesise each fragment separately, concatenating the resulting audio
- **FR-009**: For each synthesised audio, the system MUST use the configured ASR model to transcribe both the synthetic audio and the corresponding original human recording
- **FR-010**: The system MUST compute the following metrics per `(prompt_id, model_name)` pair: `synth_wer`, `synth_cer`, `real_wer`, `real_cer`, `wer_degradation` (synth_wer - real_wer), `cer_degradation`, `duration`, `silence_ratio`
- **FR-011**: The system MUST compute WER and CER against the reference text from `prompts.jsonl`, after applying normalisation: remove punctuation, remove diacritics, collapse whitespace, and unify alef variants (أ, إ, ا → ا)
- **FR-012**: The system MUST automatically accept a synthetic sample only when ALL of the following are true: `synth_wer ≤ max_absolute_wer`, `wer_degradation ≤ max_wer_degradation`, `duration` within `[min_duration_sec, max_duration_sec]`, `silence_ratio ≤ max_silence_ratio`
- **FR-013**: The system MUST write one entry per evaluated `(prompt_id, model_name)` pair to `data/quality.jsonl` with fields: `id`, `model`, `synth_wer`, `synth_cer`, `real_wer`, `real_cer`, `wer_degradation`, `cer_degradation`, `real_transcription`, `synth_transcription`, `duration`, `silence_ratio`, `mos`, `mcd`, `accepted`
- **FR-014**: The system MUST cache original recording transcriptions in `data/real_wer_cache.json` keyed by prompt ID, and reuse cached transcriptions across TTS models and pipeline re-runs
- **FR-015**: The system MUST handle missing original audio by setting `real_wer`, `real_cer`, `wer_degradation`, and `cer_degradation` to null, and judging the sample solely on `synth_wer` and acoustic features
- **FR-016**: The system MUST skip quality assessment for any `(prompt_id, model_name)` pair whose entry already exists in `quality.jsonl` (resumability)
- **FR-017**: The system MUST estimate a proxy Mean Opinion Score (MOS) for each synthetic sample as a supplementary metric (not used in acceptance logic), falling back to a WER-and-silence-based heuristic if the predictor model is unavailable
- **FR-018**: The system MUST compute Mel Cepstral Distortion (MCD) between each synthetic audio and its corresponding original recording as a supplementary metric (not used in acceptance logic), setting MCD to null when original audio is unavailable
- **FR-019**: The system MUST clear GPU memory between model switches to prevent out-of-memory errors
- **FR-020**: The system MUST fall back to CPU synthesis if the configured GPU device is unavailable or if repeated out-of-memory errors occur during synthesis
- **FR-021**: The system MUST read all configuration values (TTS model IDs, ASR model ID, quality thresholds, synthesis settings, GPU settings) from `config.yaml` via the `PipelineConfig` object — no hard-coded values

### Key Entities

- **Manifest Entry**: A single row in `data/manifest.jsonl` recording a successful synthesis. Fields: `id`, `model`, `audio_path`, `duration`, `text`, `synthesis_time`. Written once per successful synthesis, never modified. Used by quality assessment to locate synthetic audio files.

- **Quality Entry**: A single row in `data/quality.jsonl` recording the evaluation result for one `(prompt_id, model_name)` pair. Fields: `id`, `model`, `synth_wer`, `synth_cer`, `real_wer`, `real_cer`, `wer_degradation`, `cer_degradation`, `real_transcription`, `synth_transcription`, `duration`, `silence_ratio`, `mos`, `mcd`, `accepted`. Consumed by Phase 4 (Training-Ready Export) for best-selection logic.

- **Real WER Cache**: A JSON file (`data/real_wer_cache.json`) mapping prompt IDs to their original recording ASR transcriptions and WER/CER scores. Computed once per prompt, reused across all TTS model evaluations. Reduces ASR inference by 75% for 4-model runs.

- **Failed Synthesis Log**: A JSONL file (`data/failed.jsonl`) recording synthesis attempts that exhausted all retries. Fields: `id`, `model`, `error`, `timestamp`. Used for debugging and for identifying which prompts are problematic for specific models.

- **Synthetic Audio File**: A WAV file generated by a TTS model for a specific prompt, saved with naming convention `{id}_{model_name}.wav`. Referenced by both the manifest and quality entries.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every prompt in `prompts.jsonl` produces exactly one synthetic audio file per configured TTS model (4 files per prompt for a 4-model configuration), unless synthesis fails and is logged to `failed.jsonl`
- **SC-002**: Every successfully synthesised `(prompt_id, model_name)` pair has a corresponding entry in both `manifest.jsonl` and `quality.jsonl` with all required fields populated
- **SC-003**: The pipeline completes a full 4-model run on a T4 16GB GPU without out-of-memory errors, processing one model at a time with memory cleanup between models
- **SC-004**: Re-running the pipeline when `manifest.jsonl` and `quality.jsonl` already exist does not duplicate any entries — only missing `(prompt_id, model_name)` pairs are processed
- **SC-005**: Original recording ASR transcriptions are computed at most once per prompt ID (cached in `real_wer_cache.json`), regardless of how many TTS models are configured
- **SC-006**: Every entry in `quality.jsonl` has a valid `accepted` boolean value that correctly reflects whether all enabled quality checks pass
- **SC-007**: WER computation normalises both reference and ASR output by removing punctuation, removing diacritics, collapsing whitespace, and unifying alef variants — ensuring trivial orthographic differences do not inflate WER
- **SC-008**: Failed syntheses (after all retries) are logged to `failed.jsonl` and do not block the pipeline from continuing
- **SC-009**: All configuration values (model IDs, thresholds, retry counts, GPU settings) are read from `PipelineConfig` with zero hard-coded values

## Clarifications

### Session 2026-05-12

1. **MOS predictor**: Use a pre-trained MOS estimation model (loaded from Hugging Face or local file), with WER-and-silence heuristic as fallback if the pre-trained model fails to load. Model paths are provided in config via Hugging Face identifiers.

2. **TTS wrapper**: Each TTS model has a different Hugging Face loading/inference API. Use an abstract base class (`BaseTTS`) with a `synthesize(text, output_path)` method, plus model-specific adapter subclasses. The `type` field in config selects the correct adapter. All model paths are Hugging Face identifiers provided in config.

3. **Stale cache invalidation**: Auto-invalidate output files when config changes. Hash the relevant config section for each output file (`manifest.jsonl`, `quality.jsonl`, `real_wer_cache.json`). If the hash changes between runs, warn the user and reset (delete) that file. Safe by default.

4. **WER punctuation normalisation**: Strip both Arabic punctuation (،؛؟！） and Latin punctuation (,.!?;:) before WER/CER computation. This covers code-switched text fully.

5. **ASR evaluation loop**: Per-prompt — ASR runs inside the prompt loop for each model. Simpler resumability (skip by `(id, model)` pair). Each prompt is fully synthesised + evaluated before moving to the next. Matches PLAN.md's "immediately evaluate" wording.

## Assumptions

- All TTS models configured in `config.yaml` are publicly accessible on Hugging Face or accessible via the configured `hf_token`
- Each TTS model can be loaded and used for inference on a single GPU with ≤14 GB VRAM (one at a time)
- The ASR model (`NAMAA-Space/EgypTalk-ASR-v2`) can transcribe Egyptian Arabic speech with sufficient accuracy to make WER a meaningful quality metric
- `data/prompts.jsonl` and `audio/originals/` exist and are valid outputs from Phase 1
- The original human recordings in `audio/originals/` are at a sample rate compatible with the ASR model (or can be resampled)
- TTS models accept text input in Arabic script and produce WAV audio at their configured sample rate
- Code-switching in prompt texts (e.g., Arabic-English mix) is handled by the TTS models as-is; mispronunciations will be caught by the WER quality check
- The proxy MOS predictor model (if available) is small enough (≤1 MB) to coexist in GPU memory alongside the ASR model
- MCD computation requires both synthetic and original audio to be resampled to a common sample rate (e.g., 16 kHz)
- The pipeline operator does not change the configuration between TTS model iterations within a single pipeline run
- Duplicate texts in `prompts.jsonl` are allowed and processed independently; grouping by text hash is a Phase 4 concern
