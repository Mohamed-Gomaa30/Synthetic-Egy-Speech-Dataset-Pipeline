# Research: Phase 1 — Prompt Extraction

**Feature**: 002-prompt-extraction
**Date**: 2026-05-12
**Status**: Complete

## Research Tasks

### R1: Hugging Face Dataset Loading Method

**Decision**: Use the `datasets` library's `load_dataset()` function with the dataset identifier, split, and authentication token from `PipelineConfig`.

**Rationale**: The `datasets` library is already a project dependency (Phase 0 `requirements.txt`). It handles downloading, caching, streaming, and authentication natively. The dataset `MohamedGomaa30/Egyptian-Speech-Audio-Text-1k` is a standard HF dataset that `load_dataset()` can load directly.

**Implementation**:
- `load_dataset(config.source.dataset_id, split=config.source.split, token=config.hf_token)`
- If `config.source.sample_limit` is set, slice the dataset: `dataset.select(range(limit))`
- Access columns via `config.source.text_column` and `config.source.audio_column`

**Alternatives Considered**:
- Manual HTTP download — rejected because `datasets` library handles caching, authentication, and format conversion automatically
- Streaming mode (`streaming=True`) — rejected because the dataset is small (~1000 rows) and we need random access for resumability; full download is simpler and enables slicing

---

### R2: Audio Extraction from HF Dataset Audio Column

**Decision**: Use the `soundfile` library to write audio bytes from the HF dataset's audio column to local WAV files in `audio/originals/`.

**Rationale**: The HF `datasets` library decodes audio columns into dictionaries with `array` (numpy array of samples), `sampling_rate` (int), and `path` (original filename). The `soundfile` library can write numpy arrays as WAV files efficiently. It is lightweight, well-maintained, and handles various audio formats.

**Implementation**:
- Each audio entry from the dataset column is a dict: `{"array": np.ndarray, "sampling_rate": int, "path": str}`
- Write to `audio/originals/{id}.wav` using `soundfile.write(path, array, sampling_rate)`
- Skip extraction if file already exists (resumability)

**Alternatives Considered**:
- `scipy.io.wavfile` — rejected because it doesn't handle float32 arrays natively (requires int16 conversion)
- `wave` module (stdlib) — rejected because it requires manual framing and is low-level
- `torchaudio` — rejected because it adds a heavy GPU dependency for a CPU-only operation
- Direct byte copy — rejected because the HF dataset decodes audio to numpy arrays, not raw bytes

---

### R3: Arabic Diacritic Removal

**Decision**: Use a Unicode category filter to strip diacritics (tashkeel) from Arabic text.

**Rationale**: Arabic diacritics (tashkeel) are Unicode characters in the Arabic Extended-B range (U+064B–U+065F, U+0670) that represent vowel marks and other phonetic guides. They are rarely used in everyday Egyptian Arabic writing and would confuse TTS engines. A Unicode category filter is reliable, language-agnostic, and doesn't require external NLP libraries.

**Implementation**:
- Define a regex pattern that matches Arabic diacritic characters: `[\u064B-\u065F\u0670]`
- Use `re.sub()` to remove them from the text
- This preserves all base Arabic letters including alef variants (أ, إ, ا)

**Alternatives Considered**:
- `camel_tools` normaliser — rejected because it adds a heavy dependency and would also normalise alef variants (violates spec requirement to preserve them)
- `pyarabic` — rejected for similar reasons; it tends to unify letter forms
- `unicodedata.category` filtering — viable but regex on specific code point ranges is more explicit and predictable

---

### R4: Arabic Content Detection for Filtering

**Decision**: Count Arabic letters (Unicode Arabic block U+0600–U+06FF) in the normalised text. A row passes the filter if it contains at least 2 Arabic letters (one Arabic "word" minimum).

**Rationale**: The spec requires filtering rows with fewer than 2 Arabic letters. The Unicode Arabic block U+0600–U+06FF covers Arabic letters, diacritics, and common symbols. After diacritic removal (R3), counting characters in this range gives the number of Arabic letters. A threshold of 2 ensures at least one Arabic word (most Arabic words are 2+ letters).

**Implementation**:
- After normalisation (diacritics already stripped), count characters matching `[\u0600-\u06FF]`
- If count < 2, the row is excluded from `prompts.jsonl`
- The source dataset has no empty fields, so this filter is a safety net only

**Alternatives Considered**:
- Regex word detection (`re.findall(r'[\u0600-\u06FF]{2,}', text)`) — viable but character counting is simpler and equivalent after diacritic removal
- `langdetect` or `fasttext` language detection — rejected because it adds heavy dependencies for a simple character count task
- Percentage-based filter (e.g., 50% Arabic) — rejected as unnecessarily strict for the expected data

---

### R5: Resumability Strategy for JSONL Writer

**Decision**: Read existing `prompts.jsonl` on startup, collect all `id` values into a set, and skip rows whose `id` is already in the set. Append new entries to the file.

**Rationale**: The spec requires resumability: re-running must not duplicate entries. The `id` format (`egy_0001`) is deterministic (based on row index), so checking for existing IDs is reliable. Append-only writing is safe and efficient. For a ~1000-row dataset, loading the existing JSONL is fast.

**Implementation**:
- On startup, if `data/prompts.jsonl` exists, read all lines and extract `id` values into a `set[str]`
- For each dataset row, if its `id` is in the set, skip it
- Append new entries to the file using `open(path, "a")` mode
- Similarly, skip audio extraction if `audio/originals/{id}.wav` already exists

**Alternatives Considered**:
- File locking — rejected as unnecessary for a single-process pipeline
- Temporary file + atomic rename — rejected as overkill for append-only JSONL; individual line writes are already atomic at the OS level
- Database-backed state — rejected as over-engineered for a simple file-based pipeline

---

### R6: Error Handling for Missing or Invalid Dataset Columns

**Decision**: Validate that the configured `text_column` and `audio_column` exist in the loaded HF dataset before processing. If either is missing, raise a clear error and exit.

**Rationale**: The Phase 0 validator checks config structure, but cannot verify that column names match the actual HF dataset schema. Phase 1 must catch this mismatch at load time with a helpful error message.

**Implementation**:
- After `load_dataset()`, check `config.source.text_column in dataset.column_names`
- Check `config.source.audio_column in dataset.column_names`
- If either is missing, raise `ValueError(f"Column '{column}' not found in dataset. Available columns: {dataset.column_names}")`

**Alternatives Considered**:
- Silent fallback to default column names — rejected because it violates the configuration-first principle (the config must be authoritative)
- Try/except on column access — rejected because it produces less helpful error messages
