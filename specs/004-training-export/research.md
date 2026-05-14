# Research: Phase 4 — Training-Ready Export

## R1: Best-Selection Algorithm for Multi-Model TTS Output

**Decision**: Three-tier priority selection with deterministic tiebreakers.

**Rationale**:
- WER degradation is the most informative metric for selecting training-quality synthetic audio because it measures intelligibility loss relative to the human baseline. A low degradation means the TTS preserved the meaning.
- MOS is a reasonable secondary criterion because it captures perceptual quality (prosody, naturalness) that WER does not.
- Fallback to synth_wer when no accepted samples exist ensures every prompt has a representative in the training set, even if quality is imperfect.
- Deterministic tiebreakers (CER, alphabetical) prevent non-reproducible results across runs.

**Alternatives considered**:
- **Weighted scoring (e.g., 0.6×degradation + 0.4×MOS)**: Rejected because it mixes metrics on different scales and requires tuning weights. Tier-based selection is simpler and more interpretable.
- **Always select by lowest synth_wer regardless of acceptance**: Rejected because accepted samples with higher WER but lower degradation may actually be better (the degradation accounts for utterance difficulty).
- **Exclude prompts with no accepted samples from best_selection**: Rejected because training datasets benefit from complete coverage. Fallback selection with clear `selection_reason` documentation preserves transparency.

## R2: CSV Table Generation Without Heavy Dependencies

**Decision**: Use `pandas` for CSV generation with a `csv` module fallback.

**Rationale**:
- `pandas` is already an implicit dependency via `datasets` and `jiwer` (both depend on it). Adding it explicitly to `requirements.txt` ensures availability.
- Pandas provides clean aggregation (groupby, mean) for the comparison tables.
- The `csv` module fallback ensures the export still works if pandas is somehow missing (e.g., minimal installs), though with reduced functionality (no aggregation helpers).

**Alternatives considered**:
- **Pure csv module**: Rejected because aggregation code would be significantly more verbose and error-prone for computing means, rates, and breakdowns.
- **Polars**: Rejected because it is not an existing dependency and adds a new package for a minor feature.

## R3: Hugging Face Dataset Directory Layout

**Decision**: Flat JSONL files at the root of `training_dataset/` with audio paths referencing the existing `audio/` directory, plus `tables/` and `samples/` subdirectories.

**Rationale**:
- Hugging Face datasets natively support JSONL loading via `load_dataset("json", data_files="best_selection.jsonl")`.
- Audio files remain in `audio/` with paths referenced in JSONL entries. This avoids duplicating ~400MB of WAV files and keeps the dataset lightweight.
- The `tables/` and `samples/` subdirectories are supplementary and do not interfere with HF dataset loading.
- A `dataset_info.json` at the root can serve as a HF dataset card data source.

**Alternatives considered**:
- **Copy all audio into `training_dataset/audio/`**: Rejected because it duplicates ~400MB of files unnecessarily. The existing `audio/` directory is the canonical location.
- **Use HF datasets builder script**: Rejected for Phase 4 — the builder script is a separate concern (part of HF upload, not export). The JSONL format is self-contained and loadable without a custom builder.

## R4: Handling Null Metrics in Selection Logic

**Decision**: Multi-level fallback chain for null metrics during comparison.

**Rationale**:
- `wer_degradation` can be null when original audio is missing (no real_wer to compute degradation from). This is common when the source dataset has incomplete audio.
- `mos` can be null when the MOS predictor fails to load or produces an error for a specific sample.
- `synth_cer` can theoretically be null if ASR transcription fails entirely.
- The fallback chain (degradation → synth_wer among accepted, then MOS → CER → alphabetical for tiebreaks) ensures selection never fails due to null values.

**Alternatives considered**:
- **Skip entries with null metrics entirely**: Rejected because it could eliminate all candidates for a prompt, producing gaps in the training dataset.
- **Impute null values (e.g., set null MOS to 2.5)**: Rejected because imputed values could bias selection. Explicit fallback is more transparent.

## R5: Sample Subset Selection Strategy

**Decision**: Select the first N entries from best_selection.jsonl ordered by prompt ID (deterministic).

**Rationale**:
- Prompt IDs are sequential (`egy_0001`, `egy_0002`, ...), so the first N entries provide a representative cross-section of the dataset.
- Deterministic selection ensures the same subset is produced on every run, which is important for reproducibility.
- No stratification by model or quality tier is needed — the sample subset is for quick human review, not statistical analysis.

**Alternatives considered**:
- **Random sampling**: Rejected because it is non-deterministic by default and adds complexity (seeding, reproducibility).
- **Stratified sampling by model**: Rejected because the subset is for quick review, not statistical analysis. The best-selection already represents model diversity.

## R6: Idempotent Re-run Behaviour

**Decision**: Overwrite all output files on re-run. No resume logic needed.

**Rationale**:
- Unlike Phase 2+3 (which involves expensive GPU operations and runs for hours), Phase 4 is a fast CPU-only data transformation. Re-running from scratch takes seconds, not hours.
- Overwrite semantics are simpler than resume logic and eliminate the risk of stale partial state.
- The `training_dataset/` directory is purely derived from `quality.jsonl` and `prompts.jsonl` — it contains no novel data that would be lost on overwrite.

**Alternatives considered**:
- **Append-only with resume**: Rejected because it adds complexity for no practical benefit. The export phase completes in seconds.
- **Skip if output exists**: Rejected because it would produce stale results if `quality.jsonl` has changed between runs.
