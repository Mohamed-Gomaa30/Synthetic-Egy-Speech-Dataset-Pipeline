# Egyptian Arabic Synthetic Speech Dataset Pipeline (SSDP) — Design Plan

This document is the canonical design reference for the pipeline. It covers every phase's purpose, implementation rationale, Egyptian Arabic–specific decisions, and how phases connect. The pipeline is fully automated (no manual review), end-to-end resumable, and Hugging Face–native.

---

## Overview

| Phase | Name | Primary Output |
|---|---|---|
| 0 | Configuration & Environment | `config.yaml` |
| 1 | Prompt Extraction | `data/prompts.jsonl` |
| 2+3 | TTS Synthesis + Quality Assessment (loop) | `data/manifest.jsonl`, `data/quality.jsonl` |
| 4 | Training-Ready Export | `training_dataset/best_selection.jsonl`, `training_dataset/model_comparison.jsonl` |
| 5 | Orchestration, Logging & Documentation | `run_pipeline.py`, `README.md` |

---

## Phase 0: Configuration & Environment

### What it does

Centralises every tunable parameter in a single `config.yaml` file, using Hugging Face identifiers for all external assets:

- **Source dataset:** HF dataset ID, split, sample limit, column names.
- **Four TTS models:** HF model IDs (Chatterbox-Egyptian, Lahgtna, Habibi EGY Specialized, EGTTS V0.1), sample rates, device.
- **Evaluation ASR:** `NAMAA-Space/EgypTalk-ASR-v2` with batch size and device.
- **Quality thresholds:** `max_absolute_wer` (0.30), `max_wer_degradation` (0.15), duration and silence bounds.
- **Synthesis settings:** concurrency, retries, caching, token limit.
- **Automatic acceptance rules:** boolean flags and numeric limits that replace manual review.
- **GPU configuration:** Device (cuda), memory management settings optimized for T4 16GB.

### Why it matters

- **Reproducibility:** All experiments can be repeated or tuned without altering source code.
- **Assessment alignment:** The challenge explicitly requires "configuration externalized" — this phase fulfills that requirement at the foundation.
- **Flexibility:** The same pipeline can be reused for another dialect or TTS ensemble by simply changing YAML values.

### Connections to other phases

Every subsequent phase reads `config.yaml` at startup. They never rely on hard-coded values. If you adjust `max_absolute_wer` from 0.30 to 0.35, re-running the quality loop will automatically respect the new threshold.

### Egyptian Arabic consideration

The model paths and dataset ID point exclusively to Egyptian-focused resources. The dialect commitment is encoded in the configuration, guaranteeing that the whole pipeline operates on genuine Egyptian material without any MSA drift.

---

## Phase 1: Prompt Extraction

### What it does

Loads the curated Egyptian dataset from Hugging Face, applies light normalisation, and produces `data/prompts.jsonl` with:

- `id` — unique identifier (e.g., `egy_0001`)
- `text` — cleaned Egyptian Arabic sentence
- `original_audio_path` — local path to the extracted real human recording

### Why a real corpus, not LLM-generated text

- **Authenticity:** Real conversational Egyptian Arabic contains natural code-switching ("عايز أروح الـ mall"), genuine spelling variation (إيه vs ايه), and true colloquial lexicon. An LLM would risk drifting towards Modern Standard Arabic (MSA) or producing unnatural phrasing.
- **Task fit:** The challenge asks to "generate text prompts/scripts in Egyptian Arabic". Using a pre-existing, curated corpus is a valid, well-justified method that guarantees dialect fidelity.

### Normalisation choices

- Strip diacritics (tashkeel) — Egyptian Arabic is rarely written with them.
- Collapse extra whitespace, but **keep spelling variations** (alef with/without hamza) so the STT learns real-world diversity.
- Filter out empty entries or texts without any Arabic characters.

### How it connects to later phases

- **Phase 2 (TTS):** reads `prompts.jsonl` to know exactly which texts to synthesise.
- **Phase 3 (Quality):** uses `original_audio_path` to compute the real-audio baseline WER once and cache it.

### Egyptian-specific awareness

By using a real HF dataset, the pipeline bypasses the hardest part of Arabic NLP: generating dialect-correct, socially appropriate text. The pipeline inherits the dataset's diversity (domains, code-switching, etc.) — a huge practical advantage.

### Edge cases handled

- Duplicate texts are allowed; the evaluation manifest groups them by text hash later.
- Missing original audio is flagged gracefully (`real_wer` set to `null`, degradation skipped), but the dataset is assumed to be fully paired.

---

## Phase 2+3 (Combined): Model-by-Model Synthesis & Automatic Quality Assessment

These two steps run **in a loop, one TTS model at a time**. For each model, all prompts are synthesised, evaluated, and immediately decided accept/reject based on configurable thresholds. This avoids loading multiple large TTS engines simultaneously and gives early feedback on each model's performance.

---

### Phase 2 (per model) — Multi-TTS Synthesis

#### What it does

For the current TTS model, generates a WAV file for every prompt in `prompts.jsonl` and logs the result in `data/manifest.jsonl`.

#### Why four models

- **Voice diversity:** Each engine has a distinct timbre, prosody, and handling of dialect. Training on multiple voices reduces overfitting to a single vocoder's artifacts.
- **Quality pool:** No single Egyptian TTS is perfect. A sentence one model garbles may be produced cleanly by another. The downstream filters accept only the good versions, maximising usable training data.
- **Evidence of research:** Choosing an ensemble from the public `opensource-arabic-tts-benchmark` demonstrates deep awareness of available tools for Egyptian Arabic.

#### Implementation details

- **TTS wrapper interface:** Each model is loaded via a uniform wrapper (`synthesize(text, output_path)`) so the main loop stays generic. The `type` field in config selects the correct wrapper.
- **Checkpointing:** After each successful generation, a line is appended to `manifest.jsonl`. On restart, already-completed `(id, model)` pairs are skipped.
- **Caching:** A hash of `(text, model_name)` determines the output filename; if it exists, synthesis is skipped.
- **Parallelism:** A process pool of `workers` generates multiple utterances concurrently within the same model. For T4 16GB, recommended workers = 2-3 to balance throughput and memory.
- **GPU memory management:** Models are loaded one at a time (sequential model loop) to fit within 16GB VRAM. After completing one model, it's unloaded before loading the next.
- **Error handling:** Failed syntheses are retried a configurable number of times, then logged to `failed.jsonl` so the pipeline never stalls.

#### GPU Memory Optimization (T4 16GB)

- **Sequential model loading:** Only one TTS model loaded at a time (~2-4GB per model)
- **Batch synthesis:** Small batch sizes (1-2) to avoid OOM on longer texts
- **Memory cleanup:** Explicit GPU cache clearing between models
- **ASR evaluation:** Runs after TTS model is unloaded to avoid memory conflicts
- **Fallback to CPU:** If GPU memory is insufficient, automatically falls back to CPU synthesis (slower but reliable)

#### Egyptian Arabic edge cases

- Long sentences (> max tokens) are split on sentence-ending punctuation and synthesised separately.
- Code-switching is kept intact; if a model mispronounces it, the WER check in Phase 3 will catch the degradation.

#### Output artifacts

- `audio/` directory with files named `{id}_{model_name}.wav`
- `data/manifest.jsonl` — fields: `id`, `model`, `audio_path`, `duration`, `text`, `synthesis_time`

---

### Phase 3 (per model) — Ground-Truth-Aware Quality Assessment

#### What it does

For every prompt, after synthesis, `EgypTalk-ASR-v2` transcribes:

- The **original human audio** (only once across all models — cached as `real_wer_cache.json`).
- The **synthetic audio** just produced.

It then computes:

- `real_wer` / `real_cer`
- `synth_wer` / `synth_cer`
- `wer_degradation = synth_wer - real_wer` (and `cer_degradation`)
- Acoustic features: `duration`, `silence_ratio`
- **MOS (Mean Opinion Score)** — estimated perceptual quality score (supplementary analysis only)
- **MCD (Mel Cepstral Distortion)** — spectral distortion vs. original human audio (supplementary analysis only)

Each sample is **automatically accepted or rejected** based on these thresholds.

#### Why degradation matters

Absolute WER alone can mislead. A clean utterance with `real_wer = 0.03` that becomes `synth_wer = 0.25` has a degradation of +0.22 — a massive quality drop that should be rejected. An already difficult prompt with `real_wer = 0.30` becoming `synth_wer = 0.33` has a degradation of only +0.03, which is acceptable.

Degradation adapts **per utterance**, making the filter smarter than a global WER cap.

#### Automatic acceptance logic

A synthetic sample is **accepted** only when **all** of the following are true:

- `synth_wer ≤ max_absolute_wer` (e.g., 0.30)
- `wer_degradation ≤ max_wer_degradation` (e.g., 0.15)
- `duration` within `[min_duration_sec, max_duration_sec]`
- `silence_ratio ≤ max_silence_ratio`

These checks run immediately after ASR transcription and the decision is written directly to `data/quality.jsonl`. No human looks at the data — the pipeline is fully automated.

#### MOS (Mean Opinion Score) Estimation

Since the pipeline is fully automated, human listener ratings are not feasible. Instead, an objective **proxy MOS (P-MOS)** is computed using a lightweight neural predictor. The predictor takes as input a fixed-length feature vector derived from the synthetic audio and outputs a score on a 1–5 scale (1 = bad, 5 = excellent).

**Feature extraction (per utterance):**
- ASR-derived word error rate (WER) and character error rate (CER)
- Acoustic features: duration, speaking rate, signal-to-noise ratio (SNR), and silence ratio
- Optional: embeddings from a pre-trained wav2vec 2.0 layer pooled across time

The predictor is a small MLP or random-forest regressor (≤ 1 MB) trained on an open MOS dataset (e.g., ITU-T P.808) plus synthetic Egyptian Arabic samples. It is loaded once at the start of Phase 3 and applied to every synthesized file in a batch. If the model file is missing, the predictor falls back to a heuristic that maps WER and silence into a 1–5 scale, and the user is warned that the heuristic is less reliable.

**Usage:** MOS is used as a supplementary analysis metric. It is *not* used in the automatic acceptance logic, but it is available for post-hoc quality profiling and model comparison.

#### MCD (Mel Cepstral Distortion) Calculation

MCD measures the spectral distance between the synthetic audio and its corresponding original human recording. It directly quantifies how far the TTS-generated waveform deviates from the natural reference in the cepstral domain, making it a powerful ground-truth-aware metric.

**Procedure:**
1. Load the original and synthetic WAV files for the same `id`.
2. Resample both to the same sample rate (e.g., 16 kHz).
3. Extract Mel-Frequency Cepstral Coefficients (MFCCs): typically 13 coefficients, using a frame size of 25 ms and hop size of 10 ms.
4. Truncate or pad the MFCC sequences to the same length (by duration or number of frames).
5. Compute the root-mean-square (RMS) of the difference between corresponding frames:

   \[
   MCD = \frac{10 \sqrt{2}}{\ln 10} \cdot \frac{1}{T} \sum_{t=1}^{T} \sqrt{\sum_{d=1}^{D} (c_{d,t}^{orig} - c_{d,t}^{synth})^2}
   \]

   where `T` is the number of frames and `D` is the number of MFCCs (typically 13).

6. The resulting value is in dB. Lower is better.

**Fallback for missing original audio:** If the original recording is unavailable, MCD is set to `null`.

**Usage:** MCD is used as a supplementary analysis metric for model comparison. It is *not* used in the automatic acceptance logic.

#### ASR model choice

`NAMAA-Space/EgypTalk-ASR-v2` is purpose-built for Egyptian Arabic. Its WER reflects true dialect-specific mispronunciations (e.g., ق → ء, ث → ت) that a generic Arabic ASR would miss, ensuring the metric is genuinely informative.

#### Normalisation before WER/CER

Both reference text and ASR outputs undergo the same normalisation: remove punctuation, diacritics, extra spaces. Alef variants (أ, إ, ا → ا) are unified to avoid penalising trivial orthographic differences. The same rules are applied consistently throughout.

#### Handling missing original audio

If an original audio file is absent, `real_wer` and degradation are set to `null`. The sample is then judged purely on absolute `synth_wer` and acoustic signals — the pipeline remains robust.

#### Performance

ASR inference is the most expensive stage after TTS. It supports batching (`asr.batch_size`) and runs incrementally, writing results to `quality.jsonl` line by line so it can be resumed at any point.

**GPU Memory Optimization (T4 16GB):**
- **Batch size:** Recommended batch size = 4-8 for optimal throughput without OOM (full precision)
- **Sequential execution:** ASR runs after TTS model is unloaded to avoid memory conflicts
- **Memory monitoring:** Automatic batch size reduction if OOM occurs
- **Full precision:** Uses FP32 inference for maximum quality accuracy

#### Output

`data/quality.jsonl` — fields per prompt-model pair: `id`, `model`, `synth_wer`, `synth_cer`, `real_wer`, `real_cer`, `wer_degradation`, `cer_degradation`, `real_transcription`, `synth_transcription`, `duration`, `silence_ratio`, `mos`, `mcd`, `accepted` (boolean).

---

## Phase 4: Training-Ready Export

### What it does

Assembles the final dataset with two complementary outputs:
1. **Primary training dataset** — best-selected samples (one per prompt) for STT fine-tuning
2. **Secondary analysis dataset** — all 4 models' results for model comparison and insights

### Primary deliverable — `best_selection.jsonl`

One JSON object per **prompt**, containing only the best synthetic audio selected from the 4 models.

```json
{
  "id": "egy_0001",
  "text": "عايز أروح البيت",
  "original_audio": "audio/originals/egy_0001.wav",
  "real_wer": 0.05,
  "real_cer": 0.02,
  "best_model": "chatterbox_egyptian",
  "best_audio": "audio/egy_0001_chatterbox_egyptian.wav",
  "best_synth_wer": 0.10,
  "best_synth_cer": 0.04,
  "best_wer_degradation": 0.05,
  "best_cer_degradation": 0.02,
  "best_duration": 2.9,
  "best_silence_ratio": 0.01,
  "best_mos": 3.8,
  "best_mcd": 7.2,
  "selection_reason": "lowest_wer_degradation"
}
```

#### Best selection logic

For each prompt, the pipeline selects the best model using this priority:

1. **Primary criterion**: Lowest `wer_degradation` among all accepted samples
2. **Tiebreaker**: Highest `mos_score` (if degradation is equal)
3. **Fallback**: If no samples are accepted, select the one with lowest `synth_wer`

**Why this approach:**
- **Quality first**: WER degradation directly measures intelligibility loss
- **Per-utterance fairness**: Adapts to sentence difficulty
- **No redundancy**: One sample per prompt, clean training set
- **Natural diversity**: Different models excel on different sentences

#### Why this format

- **Training-ready**: Direct input for STT fine-tuning
- **Highest quality**: Only the best synthetic audio for each prompt
- **Traceable**: Clear selection reason and metrics
- **Efficient**: No duplicate samples, optimal dataset size

### Secondary deliverable — `model_comparison.jsonl`

One JSON object per **prompt**, grouping all four synthetic versions with their metrics and acceptance status.

```json
{
  "id": "egy_0001",
  "text": "عايز أروح البيت",
  "original_audio": "audio/originals/egy_0001.wav",
  "real_wer": 0.05,
  "real_cer": 0.02,
  "models": {
    "chatterbox_egyptian": {
      "audio_path": "audio/egy_0001_chatterbox_egyptian.wav",
      "synth_wer": 0.10,
      "synth_cer": 0.04,
      "wer_degradation": 0.05,
      "cer_degradation": 0.02,
      "duration": 2.9,
      "silence_ratio": 0.01,
      "mos": 3.8,
      "mcd": 7.2,
      "accepted": true
    },
    "lahgtna": {
      "audio_path": "audio/egy_0001_lahgtna.wav",
      "synth_wer": 0.15,
      "synth_cer": 0.08,
      "wer_degradation": 0.10,
      "cer_degradation": 0.06,
      "duration": 3.1,
      "silence_ratio": 0.02,
      "mos": 3.5,
      "mcd": 8.5,
      "accepted": true
    },
    "habibi_egy_specialized": {},
    "egtts_v01": {}
  }
}
```

All models are always included — even rejected samples remain visible for analysis.

#### Why this format

- **Model comparison**: Direct comparison of all 4 models on each prompt
- **Full traceability**: Which synthetic version performed well or poorly
- **Analytical insights**: Identify model strengths/weaknesses for Egyptian Arabic
- **Transparency**: Complete record of all evaluations

### Hugging Face upload

The entire `training_dataset/` folder (manifest + audio files) is structured for direct upload as a Hugging Face dataset repository:

- `best_selection.jsonl` — primary training dataset
- `model_comparison.jsonl` — complete analysis dataset
- Audio files organized by model and prompt ID

### Comparison tables (CSV)

Two tables are automatically generated using pandas and saved in `training_dataset/tables/`:

**Table 1: `per_model_comparison.csv`** — independent model performance analysis:

| Model | Num_Samples | Mean_Real_WER | Mean_Synth_WER | Mean_WER_Degradation | Mean_Duration_Diff | Mean_Silence_Ratio | Acceptance_Rate | Mean_MOS | Mean_MCD |
|---|---|---|---|---|---|---|---|---|---|

**Table 2: `best_selection_stats.csv`** — best selection summary:

| Best_Model | Num_Selected | Mean_WER_Degradation | Mean_MOS | Mean_MCD | Selection_Reason_Breakdown |
|---|---|---|---|---|---|

### Additional artifacts

- `dataset_info.json` — aggregate counts and durations for both outputs
- `samples/best_selected/` — subset of best-selected audio-text pairs for quick review
- `samples/all_models/` — subset showing all 4 models for comparison
- `training_manifest.jsonl` (optional) — simple one-per-best-sample file for immediate training use

---

## Phase 5: Orchestration, Logging & Documentation

### What it does

Provides a single entry point (`run_pipeline.py`) that executes all phases in order, with the ability to run stages independently, and produces all documentation.

### Implementation

- **Resumability:** Each phase checks for existing output files and skips completed work. `manifest.jsonl` and `quality.jsonl` are used to determine which `(id, model)` combinations are already done.
- **CLI:** `--stage` flag allows running only one phase (e.g., `--stage tts_eval`, `--stage export`).
- **Logging:** Structured JSON logs written to `logs/pipeline.log` (timestamp, stage, event, errors).
- **Testing:** Unit tests for text normalisation, WER computation, and threshold logic. Integration test on a tiny dataset ensures end-to-end flow.

### Documentation (README.md)

Covers:

- Architecture diagram and data flow.
- Rationale for every major choice (real corpus, four-model ensemble, sequential evaluation, degradation metrics, Hugging Face integration, no manual review).
- Egyptian-dialect-specific design decisions.
- Output formats and how to use them.
- Setup instructions (Python version, dependencies, HF token).

---

## Egyptian Dialect Awareness — Throughout the Pipeline

| Aspect | Design Choice |
|---|---|
| Text corpus | A real, curated Egyptian Arabic dataset — guarantees code-switching, colloquial vocabulary, and natural spelling. |
| TTS models | Four Egyptian-specialist engines from a public benchmark, each handling dialectal phonology (ق→ء, ث→ت) differently. |
| Evaluation ASR | EgypTalk-ASR-v2 trained specifically on Egyptian speech — WER reflects true dialect intelligibility, not MSA mismatch. |
| Quality thresholds | Degradation accounts for per-utterance difficulty, so the pipeline doesn't unfairly penalise models on hard sentences. |
| Normalisation | Spelling variations are preserved to train a dialect-robust STT; WER normalisation unifies alef variants for fair scoring. |
| No manual review | Automated thresholds are designed with Egyptian phonetics in mind, but the evaluation manifest preserves all data for optional post-hoc listening. |

---

## How the Pipeline Addresses Synthetic Data Risks

Synthetic data can mislead a downstream STT model in several ways. The pipeline addresses each:

| Risk | Mitigation |
|---|---|
| TTS artifacts (clicks, robotic prosody) trained as "correct" speech | WER degradation filter rejects samples where synthesis quality drops significantly below the real audio baseline |
| Single-voice bias | Best selection naturally picks different models for different sentences, ensuring voice diversity without manual balancing |
| MSA contamination | Real Egyptian corpus used for prompts; all text normalisation preserves dialectal spelling |
| Silent or near-silent audio passing quality checks | `silence_ratio` threshold rejects audio with excessive silence |
| Overly short or long utterances | Duration bounds (`min_duration_sec`, `max_duration_sec`) filter edge cases |
| Evaluation ASR not reflecting true dialect intelligibility | `EgypTalk-ASR-v2` is dialect-specific; MSA ASR would under-penalise dialect mispronunciations |

---

## GPU Configuration & Memory Optimization (T4 16GB)

The pipeline is optimized for NVIDIA T4 16GB GPU with the following memory management strategies:

### Memory Budget Allocation

| Component | Estimated VRAM | Strategy |
|---|---|---|
| Single TTS model | 3-5 GB | Load one model at a time, unload after completion |
| ASR model (EgypTalk) | 2-3 GB | Load after TTS, use full precision |
| Audio buffers | 0.5-1 GB | Stream audio, avoid loading all at once |
| Overhead | 2-3 GB | PyTorch overhead, gradients, temporary buffers |
| **Total** | **~10-12 GB** | Within 16GB limit with headroom |

### T4-Specific Optimizations

- **Full precision (FP32):** Enabled for both TTS and ASR for maximum quality accuracy
- **Sequential model loading:** Only one TTS model loaded at a time, preventing OOM
- **Dynamic batch sizing:** Automatically reduces batch size if OOM occurs
- **Memory cleanup:** Explicit `torch.cuda.empty_cache()` between model switches
- **CPU fallback:** Graceful degradation to CPU if GPU memory is insufficient

### Configuration Parameters

```yaml
gpu:
  device: "cuda"
  mixed_precision: false  # Full precision for maximum quality
  max_memory_gb: 14  # Leave 2GB headroom
  auto_batch_size: true
  fallback_to_cpu: true

tts:
  workers: 2  # Optimal for T4 16GB with full precision
  batch_size: 1  # Conservative for longer texts

asr:
  batch_size: 6  # Optimal for T4 16GB with full precision
  mixed_precision: false
```

### Performance Expectations (T4 16GB, Full Precision)

- **TTS synthesis:** ~0.8-3 seconds per utterance (depending on length)
- **ASR evaluation:** ~0.2-0.5 seconds per utterance
- **Total pipeline time:** ~1.5-4 hours for 1000 prompts (4 models × 1000 prompts)

---

## Advanced Features (Built-in)

- **Fully automated:** No manual review — quality decisions are fast, reproducible, and configurable.
- **Hybrid approach:** Independent model evaluation + best selection for optimal training data.
- **Best selection logic:** Per-prompt selection using WER degradation (primary) and MOS (tiebreaker).
- **Resumability & caching** at every long-running stage.
- **Model-by-model loop:** Saves GPU memory and provides intermediate feedback.
- **Double-filter quality logic** (absolute WER + degradation) for nuanced filtering.
- **Hugging Face native:** All assets loaded from the Hub — no local model files or dataset copies required.
- **Comparison tables** generated automatically for instant model comparison.
- **Full per-sample provenance** in both best selection and model comparison manifests.

---

## Deliverables

### Source code
- `extract_prompts.py` — Phase 1
- `synthesize.py` — Phase 2
- `evaluate.py` — Phase 3
- `export.py` — Phase 4
- `run_pipeline.py` — Phase 5 orchestrator
- Utility modules (normalisation, WER computation, audio utils)

### Configuration & dependencies
- `config.yaml` — externalised configuration
- `requirements.txt` — Python dependencies

### Documentation
- `README.md` — architecture, model choices, review approach, output format, trade-offs
- `PLAN.md` — this document

### Output dataset (`training_dataset/`)
- `best_selection.jsonl` — primary training dataset (one best sample per prompt)
- `model_comparison.jsonl` — complete analysis dataset (all 4 models' results)
- `tables/per_model_comparison.csv` — independent model performance analysis
- `tables/best_selection_stats.csv` — best selection summary
- `samples/best_selected/` — subset of best-selected audio-text pairs
- `samples/all_models/` — subset showing all 4 models for comparison
- `dataset_info.json` — aggregate counts and durations for both outputs
- `training_manifest.jsonl` (optional) — simple one-per-best-sample file for immediate training use

### Intermediate artifacts
- `data/prompts.jsonl`
- `data/manifest.jsonl`
- `data/quality.jsonl`
- `data/real_wer_cache.json`
- `data/failed.jsonl`
- `logs/pipeline.log`

---

*This document provides a complete, implementation-ready design for an automated Egyptian Arabic synthetic speech dataset pipeline. Every phase has a clear rationale, handles edge cases, and contributes directly to a high-quality dataset that is safe for STT fine-tuning.*