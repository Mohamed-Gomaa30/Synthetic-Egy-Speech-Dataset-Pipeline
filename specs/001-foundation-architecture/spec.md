# Feature Specification: Phase 0 — Configuration & Environment

**Feature Branch**: `001-foundation-architecture`
**Created**: 2026-05-11
**Status**: Draft
**Input**: PLAN.md Phase 0 (lines 19–46): Centralise every tunable parameter in a single `config.yaml`, using Hugging Face identifiers for all external assets.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Pipeline Operator Configures a New Run (Priority: P1)

A pipeline operator wants to start a fresh run with the default Egyptian Arabic TTS ensemble. They create or review `config.yaml`, verify all HF identifiers are correct, and launch the pipeline. Every subsequent phase reads this single file — no hard-coded values anywhere.

**Why this priority**: Without a valid configuration file, no other phase can run. This is the foundational gate for the entire pipeline.

**Independent Test**: Can be fully tested by generating `config.yaml` with default values, then verifying that every expected key exists, every HF identifier is a valid string, every threshold is within documented bounds, and the file parses without error. Delivers a complete, validated configuration ready for downstream phases.

**Acceptance Scenarios**:

1. **Given** the pipeline repository is freshly cloned, **When** the configuration module is invoked with no arguments, **Then** a `config.yaml` is produced containing all required sections (dataset, tts_models, asr, quality, synthesis, gpu, acceptance) with default values.
2. **Given** an existing `config.yaml`, **When** any downstream phase starts, **Then** it reads all its parameters exclusively from `config.yaml` — no hard-coded defaults in source code.
3. **Given** a `config.yaml` with an invalid HF model ID (empty string or malformed), **When** configuration is validated, **Then** a clear error message identifies the invalid field and the pipeline does not proceed.

---

### User Story 2 — Researcher Swaps a TTS Model (Priority: P2)

A researcher wants to replace one of the four default TTS models with a different Egyptian Arabic model. They edit the model ID and relevant parameters in `config.yaml`, then re-run the pipeline without changing any source code.

**Why this priority**: Demonstrates the configuration-first principle — the pipeline adapts to new models via YAML changes alone, which is critical for experimentation.

**Independent Test**: Can be tested by changing a single `model_id` value in `config.yaml`, then verifying that the pipeline loads the new model identifier and the rest of the configuration remains valid.

**Acceptance Scenarios**:

1. **Given** a valid `config.yaml` with four TTS model entries, **When** the user replaces one `model_id` with a different valid HF identifier and sample rate, **Then** the configuration validates successfully and the new model is reflected in the loaded configuration.
2. **Given** a `config.yaml` with a TTS model entry missing a required field (e.g., `model_id` or `sample_rate`), **When** configuration is validated, **Then** a specific error message identifies the missing field.

---

### User Story 3 — Operator Adjusts Quality Thresholds (Priority: P3)

An operator wants to relax the WER degradation threshold from 0.15 to 0.20 to accept more samples in a low-resource scenario. They edit the `quality` section of `config.yaml` and re-run only the quality assessment stage.

**Why this priority**: Quality thresholds are the most frequently tuned parameters; ensuring they are externalized and respected by all phases is essential for reproducibility.

**Independent Test**: Can be tested by changing `max_wer_degradation` in `config.yaml`, then verifying that the quality assessment stage uses the new value without any code changes.

**Acceptance Scenarios**:

1. **Given** a `config.yaml` with `max_wer_degradation: 0.15`, **When** the user changes it to `0.20` and re-runs the quality assessment, **Then** samples with degradation between 0.15 and 0.20 are now accepted.
2. **Given** a `config.yaml` with `max_absolute_wer` set to a negative value, **When** configuration is validated, **Then** a validation error rejects the invalid threshold.

---

### User Story 4 — GPU Operator Configures Memory Settings (Priority: P4)

An operator on a T4 16GB GPU wants to ensure the pipeline respects memory limits. They verify the `gpu` section specifies full precision, the correct device, and appropriate memory limits.

**Why this priority**: GPU misconfiguration causes runtime OOM crashes; externalizing GPU settings prevents this and allows adaptation to different hardware.

**Independent Test**: Can be tested by loading the `gpu` section of `config.yaml` and verifying all memory-related parameters match T4 16GB constraints (device=cuda, mixed_precision=false, max_memory_gb ≤ 14).

**Acceptance Scenarios**:

1. **Given** default `config.yaml` GPU settings, **When** loaded on a T4 16GB system, **Then** `device` is `cuda`, `mixed_precision` is `false`, `max_memory_gb` is ≤ 14, and `fallback_to_cpu` is `true`.
2. **Given** a `config.yaml` with `max_memory_gb` set higher than available GPU memory, **When** configuration is validated, **Then** a warning is emitted (not an error — the pipeline can still attempt to run with dynamic batch sizing).

---

### Edge Cases

- What happens when `config.yaml` is missing entirely? The pipeline must not proceed; a clear message directs the user to generate one.
- What happens when a required section (e.g., `quality`) is present but empty? Validation must catch it and report missing keys.
- What happens when `sample_limit` in the dataset section is set to 0 or negative? Validation must reject it.
- What happens when two TTS model entries share the same `name` key? Validation must reject duplicate model names.
- What happens when the YAML file has syntax errors? A parse error must be caught and reported with line information.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST produce a single `config.yaml` file containing all tunable pipeline parameters organized in sections: `dataset`, `tts_models`, `asr`, `quality`, `synthesis`, `gpu`, `acceptance`.
- **FR-002**: System MUST reference all external assets exclusively by Hugging Face identifiers (dataset ID, model IDs) — no local file paths for HF resources.
- **FR-003**: Configuration MUST include the source dataset section with: HF dataset ID, split name, sample limit, and column names for text and audio.
- **FR-004**: Configuration MUST include exactly four TTS model entries, each with: unique name, HF model ID, sample rate, and type field for wrapper selection.
- **FR-005**: Configuration MUST include the evaluation ASR section with: HF model ID (`NAMAA-Space/EgypTalk-ASR-v2`), batch size, and device.
- **FR-006**: Configuration MUST include quality thresholds: `max_absolute_wer` (default 0.30), `max_wer_degradation` (default 0.15), `min_duration_sec`, `max_duration_sec`, and `max_silence_ratio`.
- **FR-007**: Configuration MUST include synthesis settings: concurrency (workers), retry count, caching toggle, and token limit for long sentences.
- **FR-008**: Configuration MUST include GPU settings: device, mixed_precision (default false), max_memory_gb, auto_batch_size toggle, and fallback_to_cpu toggle.
- **FR-009**: Configuration MUST include automatic acceptance rules section with boolean flags and numeric limits that define fully automated quality decisions.
- **FR-010**: System MUST validate `config.yaml` on load: all required keys present, all HF identifiers are non-empty strings, all numeric thresholds within documented bounds, no duplicate TTS model names.
- **FR-011**: System MUST reject invalid configurations with clear, field-specific error messages and must not proceed with pipeline execution.
- **FR-012**: All subsequent phases (1–5) MUST read parameters exclusively from `config.yaml` — no hard-coded values in source code.
- **FR-013**: Configuration MUST encode the Egyptian Arabic dialect commitment: model paths and dataset ID point exclusively to Egyptian-focused HF resources, preventing MSA drift.

### Key Entities

- **Configuration File (`config.yaml`)**: The single source of truth for all pipeline parameters. Sections: dataset, tts_models, asr, quality, synthesis, gpu, acceptance.
- **TTS Model Entry**: A named configuration block within `tts_models` identifying one Egyptian Arabic TTS engine via its HF model ID, sample rate, and type. There are exactly four per pipeline run.
- **Quality Thresholds**: Numeric bounds (WER, degradation, duration, silence) that govern automatic sample acceptance/rejection decisions in Phase 3.
- **GPU Profile**: Memory and precision settings that constrain how models are loaded and inference is executed, ensuring the pipeline stays within T4 16GB limits.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A generated `config.yaml` with default values passes validation with zero errors.
- **SC-002**: Every parameter consumed by Phases 1–5 is present in `config.yaml` — a grep of the codebase finds no hard-coded threshold values, model IDs, or dataset IDs in phase implementation files.
- **SC-003**: Changing a single value in `config.yaml` (e.g., `max_wer_degradation` from 0.15 to 0.20) and re-running the pipeline causes the new value to be used without any source code modification.
- **SC-004**: Invalid configurations (missing keys, negative thresholds, empty model IDs, duplicate model names) are caught at validation time with field-specific error messages — no silent failures.
- **SC-005**: All four default TTS model entries reference Egyptian Arabic–specific HF model IDs; the dataset ID references an Egyptian Arabic corpus; the ASR model ID references `NAMAA-Space/EgypTalk-ASR-v2`.

## Assumptions

- The pipeline runs on a machine with an NVIDIA T4 16GB GPU (or compatible); GPU settings are tuned for this hardware profile.
- All Hugging Face model and dataset identifiers in the default configuration correspond to publicly accessible resources on the HF Hub.
- The user has a valid Hugging Face token if any referenced resources require authentication.
- Python 3.10+ and PyYAML (or equivalent) are available for YAML parsing and validation.
- The four default TTS models (Chatterbox-Egyptian, Lahgtna, Habibi EGY Specialized, EGTTS V0.1) remain available on Hugging Face; the operator can substitute alternatives via YAML edits.
- Full precision (FP32) is the default and recommended mode; mixed precision is opt-in via configuration but not recommended for quality-critical runs.

## Out of Scope

- Downloading or verifying the existence of HF models/datasets at configuration time (network calls are deferred to the phases that load them).
- Generating training data, synthesizing audio, or running quality assessment (those are Phases 1–4).
- Orchestrating pipeline execution (Phase 5).
- Runtime GPU memory monitoring or dynamic batch sizing implementation (those are Phase 2+3 implementation concerns; this phase only defines the configurable parameters).
- Creating the README or documentation files (Phase 5).
