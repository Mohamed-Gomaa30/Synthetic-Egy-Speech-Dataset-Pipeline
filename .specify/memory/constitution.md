<!--
Sync Impact Report:
Version change: [INITIAL] → 1.0.0
Modified principles: N/A (initial version)
Added sections:
  - Core Principles (5 principles)
  - GPU Optimization Standards
  - Data Quality Requirements
  - Development Workflow
Removed sections: N/A
Templates requiring updates:
  ✅ .specify/templates/plan-template.md (constitution check alignment)
  ✅ .specify/templates/spec-template.md (scope/requirements alignment)
  ✅ .specify/templates/tasks-template.md (task categorization)
  ⚠ .specify/templates/commands/*.md (agent-specific references review pending)
Follow-up TODOs: None
-->

# Egyptian Arabic Synthetic Speech Dataset Pipeline (SSDP) Constitution

## Core Principles

### I. Configuration-First

All pipeline parameters MUST be externalized in a single `config.yaml` file. No hard-coded values in source code. Configuration includes: source dataset IDs, TTS model IDs, ASR model IDs, quality thresholds, synthesis settings, GPU configuration, and automatic acceptance rules.

**Rationale**: Ensures reproducibility, enables easy experimentation, and aligns with SSDP requirement for "configuration externalized". Changes to thresholds or models should not require code modifications.

### II. Quality-First (NON-NEGOTIABLE)

Automated quality assessment is mandatory for all synthetic samples. Quality metrics MUST include: WER (Word Error Rate), CER (Character Error Rate), WER degradation, CER degradation, duration, silence ratio, MOS (Mean Opinion Score), and MCD (Mel Cepstral Distortion). Samples MUST pass all configured thresholds before acceptance.

**Rationale**: Prevents low-quality synthetic data from contaminating training sets. Multiple metrics provide comprehensive quality assessment. Degradation metrics account for per-utterance difficulty, making filtering smarter than global caps.

### III. Egyptian Dialect Fidelity

All text prompts and audio MUST be authentic Egyptian Arabic. No Modern Standard Arabic (MSA) drift allowed. Text normalization MUST preserve dialectal spelling variations (e.g., alef with/without hamza). TTS and ASR models MUST be Egyptian-specialized. Code-switching MUST be preserved in synthetic audio.

**Rationale**: Egyptian Arabic presents unique challenges for speech systems. Authentic dialect ensures training data reflects real-world usage. Dialect-specific models accurately capture phonological patterns (ق→ء, ث→ت).

### IV. Resumability & Reliability

All long-running stages MUST support checkpointing, caching, and resumption. Failed operations MUST be retried with configurable limits. Intermediate artifacts (manifests, logs, samples) MUST be observable. Pipeline MUST handle edge cases gracefully (missing audio, long sentences, code-switching).

**Rationale**: Synthesis and evaluation are time-consuming operations. Checkpointing prevents wasted work on failures. Caching avoids redundant computation. Observable artifacts enable debugging and transparency.

### V. Transparency & Traceability

Every synthetic sample MUST have full provenance tracking. Evaluation manifest MUST include: original audio, all 4 model outputs, quality metrics, acceptance status, and selection reason. Comparison tables MUST be generated for model performance analysis. Best selection logic MUST be clearly documented.

**Rationale**: Enables understanding of which models perform best for Egyptian Arabic. Full traceability allows debugging and quality improvement. Transparency builds trust in synthetic data quality.

## GPU Optimization Standards

### T4 16GB Configuration

Pipeline MUST be optimized for NVIDIA T4 16GB GPU with full precision (FP32). Memory budget allocation: Single TTS model (3-5 GB), ASR model (2-3 GB), Audio buffers (0.5-1 GB), Overhead (2-3 GB). Total MUST stay within ~10-12 GB with headroom.

**Memory Management Requirements**:
- Sequential model loading: Only one TTS model loaded at a time
- Dynamic batch sizing: Automatic reduction if OOM occurs
- Memory cleanup: Explicit GPU cache clearing between model switches
- CPU fallback: Graceful degradation if GPU memory insufficient

**Configuration Parameters**:
- TTS workers: 2 (optimal for T4 16GB with full precision)
- TTS batch size: 1 (conservative for longer texts)
- ASR batch size: 6 (optimal for T4 16GB with full precision)
- Mixed precision: false (full precision for maximum quality)

## Data Quality Requirements

### Quality Thresholds

Synthetic samples MUST meet ALL of the following criteria for acceptance:
- `synth_wer ≤ max_absolute_wer` (default: 0.30)
- `wer_degradation ≤ max_wer_degradation` (default: 0.15)
- `duration` within `[min_duration_sec, max_duration_sec]`
- `silence_ratio ≤ max_silence_ratio`

**Best Selection Logic**:
- Primary criterion: Lowest WER degradation among accepted samples
- Tiebreaker: Highest MOS score
- Fallback: Lowest `synth_wer` if no samples accepted

### Output Structure

Training dataset MUST include:
- `best_selection.jsonl`: Primary training dataset (one best sample per prompt)
- `model_comparison.jsonl`: Complete analysis dataset (all 4 models' results)
- Comparison tables: Per-model performance and best selection statistics
- Sample subsets: Best-selected and all-models for quick review

## Development Workflow

### Model-by-Model Sequential Processing

Pipeline MUST process TTS models sequentially (one at a time) to fit within GPU memory constraints. For each model: synthesize all prompts → evaluate quality → accept/reject based on thresholds → unload model → proceed to next model.

**Rationale**: Prevents OOM on T4 16GB GPU. Provides intermediate feedback on each model's performance. Enables early identification of model-specific issues.

### Hybrid Quality Approach

Pipeline MUST implement two complementary quality perspectives:
1. **Independent Model Evaluation**: Each model evaluated independently for model comparison
2. **Best Selection**: Per-prompt selection of highest quality sample for training

**Rationale**: Independent evaluation identifies best model for Egyptian Arabic. Best selection produces highest quality training dataset. Natural voice diversity achieved through per-prompt model selection.

### Automated Quality Gates

Quality assessment MUST be fully automated with no manual review. ASR transcription (EgypTalk-ASR-v2) MUST compute WER/CER/degradation. MOS and MCD MUST be computed for supplementary analysis. Acceptance/rejection decisions MUST be based on configurable thresholds.

**Rationale**: Ensures consistent, reproducible quality decisions. Scales to large datasets. Eliminates human bias and fatigue.

## Governance

### Constitution Authority

This constitution supersedes all other development practices. All code changes, configuration updates, and pipeline modifications MUST comply with these principles. Non-compliance MUST be justified and documented.

### Amendment Procedure

Constitution amendments require:
1. Documentation of proposed changes with rationale
2. Impact analysis on existing pipeline and data
3. Approval through documented review process
4. Migration plan for existing artifacts if needed
5. Version increment following semantic versioning (MAJOR/MINOR/PATCH)

### Compliance Review

All pull requests and code reviews MUST verify compliance with:
- Configuration-First principle (no hard-coded values)
- Quality-First principle (all quality metrics present)
- Egyptian Dialect Fidelity principle (no MSA drift)
- Resumability & Reliability principle (checkpointing, caching)
- Transparency & Traceability principle (full provenance)

### Quality Gates

Pipeline execution MUST NOT proceed if:
- Quality thresholds are not met
- Egyptian dialect fidelity is compromised
- GPU memory constraints are violated
- Required artifacts are missing or corrupted

**Version**: 1.0.0 | **Ratified**: 2026-05-11 | **Last Amended**: 2026-05-11
