# Phase 2+3 Implementation Plan: TTS Synthesis & Quality Assessment

**Branch**: `003-tts-synthesis-quality`
**Depends on**: Phase 0 (`src/config/schema.py`), Phase 1 (`data/prompts.jsonl`, `audio/originals/`)
**Spec**: `specs/003-tts-synthesis-quality/spec.md`

---

## Architecture Overview

```
run_synthesis_eval(config)
├── for each TTS model in config.tts_models:
│   ├── load_model(model_config)           # GPU, one at a time
│   ├── for each prompt in prompts.jsonl:
│   │   ├── RESUME CHECK: (id, model) in manifest_set?  → skip
│   │   ├── CACHE CHECK: wav exists on disk?             → skip synthesis, use existing
│   │   ├── split_long_text(text, max_tokens)            # FR-008
│   │   ├── synthesize_with_retry(text, output_path)     # FR-001..FR-005
│   │   ├── compute_duration(wav)                        # acoustic feature
│   │   ├── compute_silence_ratio(wav)                   # acoustic feature
│   │   ├── append_manifest_entry(id, model, ...)        # FR-003, FR-006
│   │   ├── ASR: transcribe synthetic wav                # FR-009
│   │   ├── ASR: transcribe original wav (cache-aware)   # FR-009, FR-014
│   │   ├── normalise_for_wer(ref_text, hyp_text)        # FR-011
│   │   ├── compute_wer_cer(ref, synth_hyp)              # FR-010
│   │   ├── compute_wer_cer(ref, real_hyp)               # FR-010
│   │   ├── compute_mos(synth_wav)                       # FR-017 (pre-trained + heuristic fallback)
│   │   ├── compute_mcd(original_wav, synth_wav)         # FR-018
│   │   ├── decide_acceptance(metrics, config)           # FR-012
│   │   └── append_quality_entry(...)                    # FR-013, FR-016
│   └── unload_model() + torch.cuda.empty_cache()        # FR-019
├── save_real_wer_cache()
└── log_summary()
```

---

## Module Structure

```
src/
├── synthesis/
│   ├── __init__.py              # Public API
│   ├── tts_base.py              # BaseTTS abstract class
│   ├── tts_chatterbox.py        # Chatterbox adapter
│   ├── tts_lahgtna.py           # Lahgtna/OmniVoice adapter
│   ├── tts_habibi.py            # Habibi-TTS adapter
│   ├── tts_egtts.py             # EGTTS/Coqui adapter
│   ├── tts_factory.py           # get_tts_wrapper(name, config) → BaseTTS
│   ├── text_splitter.py         # Split long texts at sentence boundaries
│   ├── audio_utils.py           # Duration, silence ratio, resampling, concatenation
│   ├── runner.py                # Main synthesis loop (model-by-model, per-prompt)
│   └── writer.py                # Manifest/failed JSONL append + resume logic
├── evaluation/
│   ├── __init__.py              # Public API
│   ├── asr_engine.py            # NeMo ASR wrapper (EgypTalk-ASR-v2)
│   ├── normalise_wer.py         # WER normalisation (punctuation + diacritics + alef unification)
│   ├── wer_cer.py               # WER/CER computation via jiwer
│   ├── mos_predictor.py         # Pre-trained MOS (UTMOSv2) + heuristic fallback
│   ├── mcd.py                   # Mel Cepstral Distortion via pymcd
│   ├── acceptance.py            # Acceptance logic (all threshold checks)
│   ├── cache.py                 # real_wer_cache.json read/write
│   └── evaluator.py             # Per-prompt evaluation orchestrator
└── config/
    └── schema.py                # Extended with MOSConfig
```

---

## Key Implementation Decisions

### 1. TTS Wrapper Architecture (Base Class + Adapters)

Each TTS model has a different API. A `BaseTTS` abstract class enforces a uniform interface:

```python
class BaseTTS(ABC):
    @abstractmethod
    def load(self, device: str) -> None: ...
    @abstractmethod
    def synthesize(self, text: str, output_path: Path) -> float: ...  # returns synthesis_time
    @abstractmethod
    def unload(self) -> None: ...
```

Model-specific adapters implement this interface. The `tts_factory.py` maps model `name` → adapter class.

**Adapter details** (from HuggingFace research):

| Model | Package | Load | Synthesize API | Output | Notes |
|-------|---------|------|---------------|--------|-------|
| Chatterbox | `chatterbox-tts` | `ChatterboxMultilingualTTS.from_checkpoint()` | `.generate(text, language_id="ar")` | Tensor at `model.sr` | Needs `pip install chatterbox-tts` |
| Lahgtna | `omnivoice` | `OmniVoice.from_pretrained(model_id)` | `.generate(text, instruct="female, Egyptian")` | `np.ndarray` at 24kHz | Needs `pip install omnivoice` |
| Habibi | `habibi-tts` | F5-TTS internals: `load_model()` + `load_vocoder()` | `infer_process(ref_audio, ref_text, gen_text, ...)` | `np.ndarray` at 24kHz | **Requires reference audio** — use first original recording |
| EGTTS | `TTS` (Coqui) | `Xtts.init_from_config()` + `.load_checkpoint()` | `.inference(text, "ar", ...)` | `dict{"wav": list}` at 24kHz | **Requires speaker conditioning audio** — use first original recording |

### 2. ASR Engine (NeMo, not HuggingFace transformers)

EgypTalk-ASR-v2 is a **NeMo FastConformer** model — it cannot use `AutoModelForSpeechSeq2Seq` or `pipeline`:

```python
from nemo.collections.asr.models import ASRModel
model = ASRModel.from_pretrained("NAMAA-Space/EgypTalk-ASR-v2")
transcriptions = model.transcribe(["sample.wav"])  # list of file paths → list of strings
```

- Requires 16 kHz mono WAV input
- `pip install nemo_toolkit` (heavy — bundles PyTorch Lightning)
- Loaded once, kept in GPU memory across all TTS model iterations (since TTS is unloaded before ASR)

### 3. MOS Prediction (Pre-trained UTMOSv2 + Heuristic Fallback)

Per user's decision: use a **pre-trained** MOS model, not heuristic-only.

**Primary**: UTMOSv2 — VoiceMOS 2024 challenge winner, language-agnostic, works on Arabic:
- `pip install git+https://github.com/sarulab-speech/UTMOSv2.git`
- Input: 16 kHz mono WAV
- Output: float (1.0–5.0 scale)
- Small enough to coexist with ASR in GPU memory

**Fallback**: WER-and-silence heuristic if UTMOSv2 fails to load:
```python
heuristic_mos = 5.0 - (synth_wer * 10) - (silence_ratio * 5)
mos = max(1.0, min(5.0, heuristic_mos))
```

### 4. WER/CER Computation (jiwer)

```python
from jiwer import wer, cer
score = wer(reference, hypothesis, reference_transform=pipeline, hypothesis_transform=pipeline)
```

Custom `jiwer.Compose` pipeline for Arabic normalisation:
- Remove Arabic punctuation: `،؛؟！`
- Remove Latin punctuation: `,.!?;:`
- Remove diacritics: `[\u064B-\u065F\u0670]`
- Unify alef variants: `أإا` → `ا`
- Collapse whitespace, strip

### 5. MCD Computation (pymcd)

```python
from pymcd.mcd import Calculate_MCD
mcd_tool = Calculate_MCD(MCD_mode="dtw")  # DTW for time-alignment
mcd_value = mcd_tool.calculate_mcd("original.wav", "synthetic.wav")
```

Both audios resampled to 16 kHz before MCD. Returns null if original audio missing.

### 6. Stale Cache Invalidation

Config section hashes are stored in output files. On load, if hash mismatches:

```python
# At top of manifest.jsonl and quality.jsonl: special first line
# {"_config_hash": "abc123...", "_schema_version": 1}
# Or: separate data/.config_hash file
```

Simpler approach: a single `data/.config_hash.json` mapping file → hash. On startup:
1. Compute current config hash for each output file's relevant section
2. Compare with stored hash
3. If mismatch: warn + delete the stale file + reset

Relevant config sections per file:
- `manifest.jsonl` → hash of `tts_models` + `synthesis` + `gpu`
- `quality.jsonl` → hash of `tts_models` + `asr` + `quality` + `acceptance` + `gpu`
- `real_wer_cache.json` → hash of `asr` + `source`

### 7. Per-Prompt Evaluation Loop

ASR evaluation happens **inside the prompt loop** (per clarification Q5):
- For each prompt: synthesise → ASR → compute metrics → write quality entry
- Resumability: skip if `(id, model)` already in `quality.jsonl`
- ASR model stays loaded across all prompts for a given TTS model iteration

---

## Config Schema Additions

### New: `MOSConfig`

```python
class MOSConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')
    model_id: str = Field(
        default="sarulab-speech/UTMOSv2",
        pattern=r'^[a-zA-Z0-9_-]+/[a-zA-Z0-9._-]+$'
    )
    device: Optional[str] = Field(default=None, pattern=r'^(cuda|cpu)$')
    fallback_to_heuristic: bool = Field(default=True)
```

### Updated: `PipelineConfig`

Add `mos: MOSConfig` field. Update `config.example.yaml` accordingly.

---

## Dependencies to Add

```
nemo_toolkit>=1.20        # EgypTalk-ASR-v2 (NeMo)
jiwer>=3.0                # WER/CER computation
pymcd>=0.3                # MCD computation
torchaudio>=2.0           # Audio resampling for MCD/ASR
chatterbox-tts            # Chatterbox Egyptian TTS
omnivoice                  # Lahgtna OmniVoice TTS
habibi-tts                 # Habibi-TTS
TTS                        # Coqui TTS (for EGTTS)
```

Note: Some of these may need `pip install git+...` format. Exact install commands TBD during implementation — the adapter will handle import errors gracefully and log which models are available.

---

## Implementation Tasks (Ordered)

### Group A: Infrastructure & Config (no GPU needed)

| Task | Description | Depends |
|------|-------------|---------|
| T001 | Add `MOSConfig` to `schema.py`, update `PipelineConfig`, update `config.example.yaml` | - |
| T002 | Add new dependencies to `requirements.txt` | - |
| T003 | Create `src/synthesis/__init__.py` with public API stubs | - |
| T004 | Create `src/evaluation/__init__.py` with public API stubs | - |
| T005 | Implement `src/evaluation/normalise_wer.py` — WER normalisation (strip Arabic+Latin punct, strip diacritics, unify alef, collapse whitespace) | Phase 1 `normalise.py` |
| T006 | Write tests for `normalise_wer.py` — Arabic punctuation, Latin punctuation, diacritics, alef variants, code-switching | T005 |
| T007 | Implement `src/evaluation/wer_cer.py` — jiwer wrapper with Arabic normalisation pipeline | T005 |
| T008 | Write tests for `wer_cer.py` — known WER/CER pairs, edge cases (empty strings, identical, completely different) | T007 |
| T009 | Implement `src/evaluation/acceptance.py` — acceptance logic with all threshold checks + disabled-check handling + null degradation | T001 |
| T010 | Write tests for `acceptance.py` — all check combinations, edge cases (null degradation, disabled checks, boundary values) | T009 |
| T011 | Implement `src/evaluation/cache.py` — `real_wer_cache.json` read/write with config hash invalidation | T001 |
| T012 | Write tests for `cache.py` — read, write, invalidation on config change, corrupted file | T011 |
| T013 | Implement `src/synthesis/audio_utils.py` — duration from WAV, silence ratio, resample, concatenate WAVs | - |
| T014 | Write tests for `audio_utils.py` — duration, silence (silent file, speech file), resample, concatenation | T013 |
| T015 | Implement `src/synthesis/text_splitter.py` — split text at sentence-ending punctuation when exceeding max_tokens | T001 |
| T016 | Write tests for `text_splitter.py` — short text (no split), long text (split), Arabic punctuation boundaries, no boundaries (force split) | T015 |
| T017 | Implement `src/synthesis/writer.py` — manifest.jsonl append, failed.jsonl append, load_existing_pairs for resume, config hash invalidation | T001 |
| T018 | Write tests for `writer.py` — append, resume skip, invalidation | T017 |

### Group B: TTS Wrappers (need model downloads, test with mocking)

| Task | Description | Depends |
|------|-------------|---------|
| T019 | Implement `src/synthesis/tts_base.py` — `BaseTTS` abstract class | T003 |
| T020 | Implement `src/synthesis/tts_factory.py` — `get_tts_wrapper()` registry | T019 |
| T021 | Write tests for `tts_factory.py` — mock adapters, registry lookup, unknown model | T020 |
| T022 | Implement `src/synthesis/tts_chatterbox.py` — Chatterbox adapter | T019, T002 |
| T023 | Write tests for `tts_chatterbox.py` — mock `ChatterboxMultilingualTTS`, verify call signatures | T022 |
| T024 | Implement `src/synthesis/tts_lahgtna.py` — Lahgtna/OmniVoice adapter | T019, T002 |
| T025 | Write tests for `tts_lahgtna.py` — mock `OmniVoice`, verify call signatures | T024 |
| T026 | Implement `src/synthesis/tts_habibi.py` — Habibi adapter (requires ref audio) | T019, T002 |
| T027 | Write tests for `tts_habibi.py` — mock F5-TTS internals, verify ref audio handling | T026 |
| T028 | Implement `src/synthesis/tts_egtts.py` — EGTTS/Coqui adapter (requires speaker conditioning) | T019, T002 |
| T029 | Write tests for `tts_egtts.py` — mock Coqui TTS, verify speaker conditioning | T028 |

### Group C: Evaluation Components (need ASR/MOS downloads, test with mocking)

| Task | Description | Depends |
|------|-------------|---------|
| T030 | Implement `src/evaluation/asr_engine.py` — NeMo ASR wrapper for EgypTalk-ASR-v2 | T004, T002 |
| T031 | Write tests for `asr_engine.py` — mock `ASRModel.transcribe`, verify 16kHz resampling | T030 |
| T032 | Implement `src/evaluation/mos_predictor.py` — UTMOSv2 wrapper + heuristic fallback | T004, T001 |
| T033 | Write tests for `mos_predictor.py` — mock UTMOSv2, test fallback heuristic, test MOS range clamping | T032 |
| T034 | Implement `src/evaluation/mcd.py` — MCD computation via pymcd (DTW mode) | T004, T013 |
| T035 | Write tests for `mcd.py` — mock pymcd, test null on missing original, test resampling | T034 |

### Group D: Orchestrators (integration)

| Task | Description | Depends |
|------|-------------|---------|
| T036 | Implement `src/evaluation/evaluator.py` — per-prompt evaluation: ASR + WER/CER + MOS + MCD + acceptance + write quality.jsonl | T007, T009, T011, T030, T032, T034, T017 |
| T037 | Write tests for `evaluator.py` — mock all sub-components, verify full evaluation pipeline for one prompt | T036 |
| T038 | Implement `src/synthesis/runner.py` — main synthesis+eval loop: model-by-model, per-prompt, GPU memory management, resumability | T019, T020, T015, T013, T017, T036 |
| T039 | Write tests for `runner.py` — mock TTS adapters + evaluator, verify loop order, resume skip, OOM fallback, model unloading | T038 |

### Group E: End-to-End Validation

| Task | Description | Depends |
|------|-------------|---------|
| T040 | E2E test: small `prompts.jsonl` (3 entries) + 1 TTS model mock → verify manifest + quality + cache files | T038, T036 |
| T041 | E2E test: resume — run with 2 prompts, interrupt, re-run → verify 0 new entries | T040 |
| T042 | E2E test: config change → verify cache invalidation + file reset | T040 |
| T043 | E2E test: missing original audio → verify null degradation, acceptance on synth_wer only | T040 |
| T044 | E2E test: failed synthesis → verify failed.jsonl entry, pipeline continues | T040 |

---

## Data Flow

```
Input:
  data/prompts.jsonl          → [{id, text, original_audio_path}, ...]
  audio/originals/*.wav       → original human recordings
  config.yaml                 → PipelineConfig

Processing (per TTS model, per prompt):
  1. Skip if (id, model) in manifest.jsonl
  2. Skip if WAV exists on disk (caching)
  3. Split text if > max_tokens
  4. TTS.synthesize(text) → WAV file
  5. Compute duration, silence_ratio
  6. Append to manifest.jsonl
  7. ASR transcribe synthetic WAV
  8. ASR transcribe original WAV (from cache if available)
  9. Normalise both transcriptions + reference text
  10. Compute WER, CER (synth vs ref, real vs ref)
  11. Compute degradation
  12. Compute MOS (UTMOSv2 or heuristic)
  13. Compute MCD (if original available)
  14. Decide acceptance
  15. Append to quality.jsonl

Output:
  audio/{id}_{model}.wav      → synthetic audio files
  data/manifest.jsonl          → synthesis log
  data/quality.jsonl           → evaluation results
  data/failed.jsonl            → failed synthesis log
  data/real_wer_cache.json     → cached original transcriptions
  data/.config_hash.json       → config hashes for invalidation
```

---

## GPU Memory Management Strategy

```
┌─────────────────────────────────────────────────────┐
│ T4 16GB Budget                                      │
│                                                      │
│ ┌──────────┐  ┌──────────┐                          │
│ │ TTS Model│  │ ASR Model│   ← NEVER simultaneous   │
│ │  3-5 GB  │  │  2-3 GB  │                          │
│ └──────────┘  └──────────┘                          │
│                                                      │
│ Flow: Load TTS → Synthesise all prompts              │
│       → Unload TTS + empty_cache()                   │
│       → Load ASR → Evaluate all prompts              │
│       → (ASR stays loaded for next TTS model)        │
│       → Load next TTS → ...                          │
│                                                      │
│ MOS predictor: loaded once with ASR, ~50MB           │
│ Headroom: 2-3 GB for PyTorch overhead               │
└─────────────────────────────────────────────────────┘
```

Actually, per the per-prompt loop design: ASR runs per-prompt (not per-model batch). So the flow is:

```
For each TTS model:
  1. Load TTS model to GPU
  2. Load ASR model to GPU (if not already loaded)
  3. For each prompt:
     a. Synthesise (TTS on GPU)
     b. Transcribe (ASR on GPU)
     c. Compute metrics (CPU)
  4. Unload TTS model + empty_cache()
  5. ASR stays loaded for next model
```

**Wait** — this means TTS + ASR are loaded simultaneously (~5-8 GB total). That's within 14 GB limit. But if it's tight, we can:
- Option A: Load ASR once at start, keep throughout (simpler, faster)
- Option B: Load/unload ASR per-model alongside TTS (safer but slower)

**Decision**: Option A (ASR loaded once). Monitor memory; if OOM, fall back to Option B.

---

## Error Handling Strategy

| Error | Action |
|-------|--------|
| TTS model fails to load | Log error, skip this model entirely, continue with remaining models |
| Single synthesis fails | Retry up to `synthesis.retries` times, then log to `failed.jsonl` |
| ASR transcription fails | Set `synth_transcription=null`, `synth_wer=null`, `synth_cer=null`, `accepted=false` |
| ASR produces empty transcription | Set `synth_wer=1.0`, `synth_cer=1.0`, `accepted=false` |
| MOS model fails to load | Fall back to heuristic, warn in logs |
| MOS inference fails for a sample | Set `mos=null` |
| MCD computation fails | Set `mcd=null` |
| Original audio missing | Set `real_wer=null`, `real_cer=null`, `wer_degradation=null`, `cer_degradation=null`, `mcd=null`; judge on synth_wer + acoustic only |
| Empty `prompts.jsonl` | Log warning, exit gracefully with 0 entries |
| GPU OOM during synthesis | Reduce batch size; if persists, fall back to CPU |
| GPU unavailable | Fall back to CPU from the start |
| `real_wer_cache.json` corrupted | Log warning, delete and rebuild from scratch |

---

## Testing Strategy

- **Unit tests**: Every module has dedicated test file with mocked external dependencies (TTS models, ASR, MOS predictor, pymcd)
- **Integration tests**: `evaluator.py` and `runner.py` tests mock sub-components but verify full pipeline flow
- **E2E tests**: Small prompt set with real file I/O but mocked GPU models
- **All tests runnable without GPU** — use `device="cpu"` in test config
- Target: >90% code coverage for `src/synthesis/` and `src/evaluation/`

---

## File Size Estimates

| Output File | Est. Size (1000 prompts, 4 models) |
|-------------|-------------------------------------|
| `data/manifest.jsonl` | ~4000 lines × ~200 bytes = ~800 KB |
| `data/quality.jsonl` | ~4000 lines × ~500 bytes = ~2 MB |
| `data/failed.jsonl` | ~0-50 lines × ~200 bytes = ~10 KB |
| `data/real_wer_cache.json` | ~1000 entries × ~100 bytes = ~100 KB |
| `audio/*.wav` | ~4000 files × ~100 KB = ~400 MB |
