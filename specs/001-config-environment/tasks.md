# Tasks: Phase 0 — Configuration & Environment

**Input**: Design documents from `/specs/001-config-environment/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/config-schema.md, quickstart.md

**Tests**: Included — pytest unit and integration tests are part of this phase since configuration validation is the core deliverable.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Single project**: `src/`, `tests/` at repository root
- Config file: `config.yaml` and `config.example.yaml` at repository root

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [x] T001 Create the directory structure: `src/config/`, `tests/unit/`, `tests/integration/` at repository root. Create empty `__init__.py` files in `src/`, `src/config/`, and `tests/` directories
- [x] T002 Create `requirements.txt` at repository root with these exact lines: `pyyaml>=6.0`, `pydantic>=2.0`, `pytest>=7.0`, `datasets>=2.14`, `transformers>=4.30`
- [x] T003 [P] Create `src/config/__init__.py` with an import line: `from src.config.schema import PipelineConfig, SourceDatasetConfig, TTSModelConfig, ASRConfig, QualityThresholdConfig, SynthesisConfig, AcceptanceRulesConfig, GPUConfig` and `from src.config.loader import load_config` and `from src.config.validator import validate_config`

**Checkpoint**: Directory structure and dependencies exist. `pip install -r requirements.txt` should succeed.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core schema definition that ALL user stories depend on. No user story work can begin until this phase is complete.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T004 Create `src/config/schema.py` defining all 8 Pydantic models as specified in `specs/001-config-environment/data-model.md`. Each model MUST use `model_config = ConfigDict(extra='forbid')`. Use Pydantic v2 syntax (`from pydantic import BaseModel, Field, field_validator, model_validator, SecretStr, ConfigDict`). The models and their exact fields are:
  - **SourceDatasetConfig**: `dataset_id: str = Field(default="MohamedGomaa30/Egyptian-Speech-Audio-Text-1k", pattern=r'^[a-zA-Z0-9_-]+/[a-zA-Z0-9._-]+$')`, `split: str = Field(default="train", min_length=1)`, `sample_limit: Optional[int] = Field(default=None, gt=0)`, `text_column: str = Field(default="text", min_length=1)`, `audio_column: str = Field(default="audio", min_length=1)`
  - **TTSModelConfig**: `name: str = Field(min_length=1)`, `model_id: str = Field(pattern=r'^[a-zA-Z0-9_-]+/[a-zA-Z0-9._-]+$')`, `sample_rate: int = Field(default=24000, gt=0)`, `device: Optional[str] = Field(default=None, pattern=r'^(cuda|cpu)$')`
  - **ASRConfig**: `model_id: str = Field(default="NAMAA-Space/EgypTalk-ASR-v2", pattern=r'^[a-zA-Z0-9_-]+/[a-zA-Z0-9._-]+$')`, `batch_size: int = Field(default=6, ge=1, le=16)`, `device: Optional[str] = Field(default=None, pattern=r'^(cuda|cpu)$')`, `mixed_precision: bool = Field(default=False)`
  - **QualityThresholdConfig**: `max_absolute_wer: float = Field(default=0.30, ge=0.0, le=1.0)`, `max_wer_degradation: float = Field(default=0.15, ge=0.0, le=1.0)`, `min_duration_sec: float = Field(default=1.0, gt=0.0)`, `max_duration_sec: float = Field(default=30.0)`, `max_silence_ratio: float = Field(default=0.3, ge=0.0, le=1.0)`. Add a `@model_validator(mode='after')` that raises `ValueError("min_duration_sec ({min}) must be less than max_duration_sec ({max})")` if `self.min_duration_sec >= self.max_duration_sec`
  - **SynthesisConfig**: `workers: int = Field(default=2, ge=1, le=8)`, `batch_size: int = Field(default=1, ge=1)`, `retries: int = Field(default=3, ge=1, le=10)`, `caching: bool = Field(default=True)`, `max_tokens: int = Field(default=500, gt=0)`
  - **AcceptanceRulesConfig**: `auto_accept: bool = Field(default=True)`, `require_duration_check: bool = Field(default=True)`, `require_silence_check: bool = Field(default=True)`, `require_wer_check: bool = Field(default=True)`, `require_degradation_check: bool = Field(default=True)`
  - **GPUConfig**: `device: str = Field(default="cuda", pattern=r'^(cuda|cpu)$')`, `max_memory_gb: int = Field(default=14, ge=8, le=64)`, `auto_batch_size: bool = Field(default=True)`, `fallback_to_cpu: bool = Field(default=True)`
  - **PipelineConfig**: `source: SourceDatasetConfig`, `tts_models: list[TTSModelConfig] = Field(min_length=4, max_length=4)`, `asr: ASRConfig`, `quality: QualityThresholdConfig`, `synthesis: SynthesisConfig`, `acceptance: AcceptanceRulesConfig`, `gpu: GPUConfig`, `hf_token: Optional[SecretStr] = Field(default=None)`. Add a `@model_validator(mode='after')` that checks: (1) duplicate TTS model names raise `ValueError("TTS model names must be unique; duplicate found: {name}")`, (2) `self.quality.max_absolute_wer < self.quality.max_wer_degradation` raises `ValueError("max_absolute_wer ({abs}) should be >= max_wer_degradation ({deg}) to avoid rejecting all samples")`

**Checkpoint**: Schema defined. `python -c "from src.config.schema import PipelineConfig"` should succeed.

---

## Phase 3: User Story 1 - Create Centralised Configuration (Priority: P1) 🎯 MVP

**Goal**: A single configuration file with all 7 sections that loads successfully into the PipelineConfig schema with no hard-coded fallbacks in consumer code.

**Independent Test**: Create `config.yaml` with all required sections, load it with `load_config()`, verify all parameter groups are present and accessible. Remove any section and verify the load fails with a clear error.

### Tests for User Story 1

- [x] T005 [P] [US1] Create `tests/unit/test_schema_defaults.py` with pytest tests that verify: (1) `PipelineConfig` can be instantiated with no arguments and all sub-models use their default values, (2) `SourceDatasetConfig().dataset_id == "MohamedGomaa30/Egyptian-Speech-Audio-Text-1k"`, (3) `GPUConfig().device == "cuda"`, (4) `QualityThresholdConfig().max_absolute_wer == 0.30`, (5) `QualityThresholdConfig().max_wer_degradation == 0.15`, (6) `SynthesisConfig().workers == 2`, (7) `SynthesisConfig().retries == 3`, (8) `AcceptanceRulesConfig().auto_accept == True`, (9) default PipelineConfig has exactly 4 TTS model entries with names `chatterbox_egyptian`, `lahgtna`, `habibi`, `egtts_v01`
- [x] T006 [P] [US1] Create `tests/unit/test_schema_reject.py` with pytest tests that verify `PipelineConfig` or sub-models raise `ValidationError` when: (1) `dataset_id` is empty string, (2) `dataset_id` does not match `namespace/name` pattern (e.g., "no_slash"), (3) `sample_limit` is 0 or negative, (4) `sample_limit` is set to a valid positive integer, (5) `tts_models` has 3 entries (too few), (6) `tts_models` has 5 entries (too many), (7) duplicate TTS model `name` values, (8) `max_absolute_wer` is 1.5 (out of range), (9) `max_absolute_wer` is -0.1 (out of range), (10) `min_duration_sec` is 0 (not gt 0), (11) `min_duration_sec >= max_duration_sec` triggers cross-field error, (12) extra unknown field on any model raises error, (13) `gpu.device` is "tpu" (invalid)

### Implementation for User Story 1

- [x] T007 [US1] Create `config.example.yaml` at repository root with the exact content from the "Example: Complete Default Configuration" section in `specs/001-config-environment/contracts/config-schema.md` (the YAML block starting with `source:` and ending with `fallback_to_cpu: true`). This is the reference configuration that operators copy to `config.yaml`
- [x] T008 [US1] Create `src/config/loader.py` with a function `load_config(path: str = "config.yaml") -> PipelineConfig`. The function must: (1) Check the file exists, raise `FileNotFoundError(f"Configuration file not found: {path}")` if not, (2) Open and read the file, catch `yaml.YAMLError` and raise `ValueError(f"Configuration file syntax error: {details}")`, (3) Call `yaml.safe_load(contents)` to get a dict, (4) Check for `HF_TOKEN` environment variable — if set, add it to the dict as `dict["hf_token"] = os.environ["HF_TOKEN"]`, (5) Call `PipelineConfig.model_validate(dict)` and return the result. Import `yaml` from `pyyaml` and `os` for env var access
- [x] T009 [US1] Add default TTS model entries to `PipelineConfig` in `src/config/schema.py`. In the `PipelineConfig` class, set `tts_models` default using `Field(default_factory=lambda: [...])` with these 4 entries as dicts: `{"name": "chatterbox_egyptian", "model_id": "oddadmix/chatterbox-egyptian-v0", "sample_rate": 24000}`, `{"name": "lahgtna", "model_id": "oddadmix/lahgtna-omnivoice-v2", "sample_rate": 24000}`, `{"name": "habibi", "model_id": "SWivid/Habibi-TTS", "sample_rate": 24000}`, `{"name": "egtts_v01", "model_id": "OmarSamir/EGTTS-V0.1", "sample_rate": 24000}`
- [x] T010 [US1] Create `tests/integration/test_config_integration.py` with pytest tests that: (1) Create a temporary YAML file with valid complete config matching `config.example.yaml`, call `load_config(temp_path)`, assert returned object is `PipelineConfig` with all sections populated, (2) Create a YAML file missing the `quality` section, call `load_config(temp_path)`, assert it raises `ValidationError`, (3) Create a YAML file with syntax error (bad indentation), call `load_config(temp_path)`, assert it raises `ValueError` with "syntax error" in message, (4) Call `load_config("/nonexistent/path.yaml")` and assert `FileNotFoundError`, (5) Create valid YAML, set `HF_TOKEN` env var, call `load_config(temp_path)`, assert `config.hf_token` is set. Use `pytest` `tmp_path` fixture for temp files and `monkeypatch` for env vars

**Checkpoint**: User Story 1 is complete. `load_config("config.example.yaml")` succeeds and returns a fully populated `PipelineConfig`. Missing sections cause clear errors. No hard-coded values exist outside the schema defaults.

---

## Phase 4: User Story 2 - Validate Configuration Values (Priority: P2)

**Goal**: Configuration validation catches all invalid values, out-of-range parameters, and conflicts before any pipeline work begins. Reports all errors at once with contextual messages.

**Independent Test**: Provide a config file with multiple deliberate errors, verify every error is detected and reported with the specific parameter name, invalid value, and expected range.

### Tests for User Story 2

- [x] T011 [P] [US2] Create `tests/unit/test_validator.py` with pytest tests that verify `validate_config()` behaviour: (1) Call `validate_config` with a valid config dict, assert it returns a list of 0 errors and 0 warnings, (2) Call with `quality.max_absolute_wer = 1.5`, assert errors list contains an entry with field path containing "max_absolute_wer", (3) Call with `quality.min_duration_sec = 10.0` and `quality.max_duration_sec = 5.0`, assert errors list contains an entry about duration bounds, (4) Call with `gpu.max_memory_gb = 5`, assert errors list contains an entry about memory below minimum, (5) Call with `gpu.device = "cuda"`, `gpu.max_memory_gb = 10`, and `synthesis.workers = 3`, assert warnings list contains an entry about OOM risk, (6) Call with 3 TTS models, assert error about "Exactly 4", (7) Call with 2 TTS models having the same `name`, assert error about duplicate names, (8) Call with unknown top-level key "quailty", assert error about unknown field with suggestion "quality", (9) Call with multiple errors simultaneously, assert ALL errors are returned (not just the first), (10) Call with `gpu.device = "cuda"` when CUDA is unavailable (`monkeypatch.setattr("torch.cuda.is_available", lambda: False)`), assert warning about CUDA unavailability

### Implementation for User Story 2

- [x] T012 [US2] Create `src/config/validator.py` with a function `validate_config(config_dict: dict, check_gpu: bool = True) -> tuple[list[dict], list[dict]]`. The function takes a raw dict (before Pydantic validation) and returns `(errors, warnings)` where each entry is a dict with keys `"field"`, `"value"`, `"message"`. The function must perform these pre-Pydantic checks before calling `PipelineConfig.model_validate()`:
  - **Unknown fields check**: For each top-level key in `config_dict` not in `{"source", "tts_models", "asr", "quality", "synthesis", "acceptance", "gpu", "hf_token"}`, add an error with message `"Unknown field '{key}' — did you mean '{closest_match}'?"` where `closest_match` is found using `difflib.get_close_matches(key, valid_keys, n=1, cutoff=0.6)`
  - **Missing sections check**: For each required key in `{"source", "tts_models", "asr", "quality", "synthesis", "acceptance", "gpu"}` not present in `config_dict`, add an error with message `"Required section '{key}' is missing from configuration"`
  - **TTS model count check**: If `tts_models` key exists but `len(config_dict.get("tts_models", [])) != 4`, add error `"Exactly 4 TTS models required; found {count}"`
  - **TTS duplicate names check**: If `tts_models` exists, extract all `name` fields, if any duplicates exist add error `"TTS model names must be unique; duplicate found: {name}"`
  - **GPU memory warning**: If `gpu.max_memory_gb < 8`, add error `"GPU max_memory_gb ({val}) is below minimum recommended (8 GB)"`. If `gpu.max_memory_gb < 12` and `synthesis.workers > 1`, add warning `"High worker count ({workers}) with limited GPU memory ({memory} GB) may cause OOM"`
  - **GPU availability check**: If `check_gpu` is True and `gpu.device == "cuda"`, try `import torch; torch.cuda.is_available()`. If CUDA is not available and `gpu.fallback_to_cpu == True`, add warning `"CUDA device configured but not available; falling back to CPU"`. If CUDA not available and `fallback_to_cpu == False`, add error `"CUDA device configured but not available and fallback_to_cpu is False; cannot proceed"`
  - Then call `PipelineConfig.model_validate(config_dict)`. If it raises `ValidationError`, iterate `e.errors()` from the exception and add each as an error dict with `"field": ".".join(str(l) for l in e["loc"])`, `"value": str(e.get("input", ""))`, `"message": e["msg"]`
  - Return `(errors, warnings)`
- [x] T013 [US2] Update `src/config/loader.py` to use `validate_config()` inside `load_config()`. After reading the YAML dict and adding the HF_TOKEN env var, call `errors, warnings = validate_config(yaml_dict)`. Print all warnings to stderr (prefixed with `"Warning: "`). If `errors` is non-empty, print all errors to stderr (prefixed with `"Error: "`), then print `"{count} configuration errors found. Fix them and re-run."` and call `sys.exit(1)`. Otherwise, return the validated `PipelineConfig` object
- [x] T014 [US2] Add a `__main__` block to `src/config/validator.py` so it can be run as `python -m src.config.validator config.yaml`. The block must: (1) Accept a positional argument for the config file path using `sys.argv`, (2) Read the file with `yaml.safe_load()`, (3) Call `validate_config(dict)`, (4) Print all warnings and errors, (5) If no errors, print `"Configuration valid: 7 sections, 4 TTS models, {param_count} parameters"` where param_count is the total number of fields across all models, (6) Exit with code 0 if valid, code 1 if errors exist
- [x] T015 [US2] Add `tests/integration/test_validator_integration.py` with pytest tests that: (1) Create a YAML file with `quality.max_absolute_wer: 1.5` and `source.dataset_id: ""` (2 errors), call `load_config(temp_path)`, assert it calls `sys.exit(1)`. Use `pytest.raises(SystemExit)`, (2) Create a valid YAML file, call `load_config(temp_path)`, assert it succeeds and returns a `PipelineConfig`, (3) Create a YAML file with `gpu.device: "cuda"` and no CUDA available (mock `torch.cuda.is_available`), assert the warning about CUDA is produced, and that it falls back gracefully when `fallback_to_cpu: true`

**Checkpoint**: User Story 2 is complete. Multiple simultaneous errors are all reported. Invalid configs cause immediate exit with clear messages. GPU availability is checked with fallback logic.

---

## Phase 5: User Story 3 - Adjust Pipeline Behaviour Without Code Changes (Priority: P3)

**Goal**: Changing any parameter in `config.yaml` takes effect on the next pipeline run without any source code modification.

**Independent Test**: Change a quality threshold value in the YAML file, reload the config, verify the new value is reflected in the returned PipelineConfig object.

### Implementation for User Story 3

- [x] T016 [P] [US3] Add `tests/integration/test_config_reload.py` with pytest tests that: (1) Create a YAML file with `max_absolute_wer: 0.30`, call `load_config(path)`, assert `config.quality.max_absolute_wer == 0.30`, then overwrite the YAML file with `max_absolute_wer: 0.35`, call `load_config(path)` again, assert `config.quality.max_absolute_wer == 0.35` — no code changes needed, (2) Create a YAML with `source.sample_limit: 10`, load and assert `config.source.sample_limit == 10`, change to `sample_limit: null`, reload and assert `config.source.sample_limit is None`, (3) Create a YAML with 4 TTS models, change one model's `model_id` to a different value, reload and assert the new model_id is in `config.tts_models`, (4) Create a YAML with `gpu.device: "cuda"`, change to `gpu.device: "cpu"`, reload and assert `config.gpu.device == "cpu"`
- [x] T017 [US3] Verify `src/config/loader.py` correctly reads the file on every call (no caching of the file content). The `load_config()` function should read from disk each time it is called. Confirm there is no module-level cache or singleton pattern. If any caching logic was accidentally added, remove it. The function must always perform a fresh `open(path)` and `yaml.safe_load()` on each invocation

**Checkpoint**: User Story 3 is complete. Config changes in YAML take effect on reload without any code modification.

---

## Phase 6: User Story 4 - Egyptian Arabic Dialect Commitment via Configuration (Priority: P4)

**Goal**: All default resource identifiers point to Egyptian Arabic–specific Hugging Face resources. Swapping identifiers for another dialect requires config changes only.

**Independent Test**: Inspect default config and verify all HF identifiers are Egyptian Arabic. Replace all identifiers with non-Egyptian ones, load config, verify it works with the new identifiers.

### Implementation for User Story 4

- [x] T018 [P] [US4] Add `tests/unit/test_dialect_commitment.py` with pytest tests that: (1) Instantiate `PipelineConfig()` with defaults, assert `config.source.dataset_id == "MohamedGomaa30/Egyptian-Speech-Audio-Text-1k"`, (2) Assert `config.asr.model_id == "NAMAA-Space/EgypTalk-ASR-v2"`, (3) Assert all 4 default TTS model IDs match the expected Egyptian identifiers: `oddadmix/chatterbox-egyptian-v0`, `oddadmix/lahgtna-omnivoice-v2`, `SWivid/Habibi-TTS`, `OmarSamir/EGTTS-V0.1`, (4) Create a PipelineConfig with all resource IDs replaced by non-Egyptian identifiers (e.g., `source.dataset_id = "some-org/levantine-dataset"`, etc.), assert it loads successfully — proving dialect swap requires config changes only
- [x] T019 [US4] Add inline comments to `config.example.yaml` (the file created in T007) documenting which identifiers are Egyptian Arabic–specific and what operators should change when adapting to a different dialect. Add a comment at the top: `# Egyptian Arabic Synthetic Speech Dataset Pipeline Configuration` and section comments like `# Source: Egyptian Arabic speech dataset from Hugging Face` before the `source:` section, `# TTS Models: Four Egyptian Arabic TTS engines` before `tts_models:`, `# ASR: Egyptian Arabic speech recognition model` before `asr:`, and a final comment: `# To adapt for a different dialect, replace all Hugging Face identifiers above with dialect-appropriate ones`

**Checkpoint**: User Story 4 is complete. Egyptian dialect commitment is verified in defaults. Dialect swap is possible through config-only changes.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [x] T020 [P] Add `config.yaml` to `.gitignore` so operators' local configurations are not committed. Add a line `config.yaml` to `.gitignore` (create the file if it does not exist). Ensure `config.example.yaml` is NOT in `.gitignore`
- [x] T021 Verify the quickstart instructions work end-to-end: (1) Run `pip install -r requirements.txt`, (2) Run `cp config.example.yaml config.yaml`, (3) Run `python -m src.config.validator config.yaml` and confirm exit code 0, (4) Run `python -c "from src.config.loader import load_config; c = load_config(); print(c.quality.max_absolute_wer)"` and confirm it prints `0.3`
- [x] T022 [P] Run all tests with `pytest tests/ -v` and confirm all pass. Fix any failures

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup (Phase 1) completion — BLOCKS all user stories
- **User Stories (Phase 3–6)**: All depend on Foundational (Phase 2) completion
- US1 depends on: Foundational only
- US2 depends on: Foundational + US1 (loader uses schema from US1)
- US3 depends on: US1 (tests reload config using loader from US1)
- US4 depends on: US1 (tests instantiate PipelineConfig from US1)
- **Polish (Phase 7)**: Depends on all user stories being complete

### User Story Dependencies

- **US1 (P1)**: Depends on Foundational (Phase 2) only — no other story dependencies
- **US2 (P2)**: Depends on Foundational + US1 (validator extends loader from US1)
- **US3 (P3)**: Depends on US1 (uses load_config from US1)
- **US4 (P4)**: Depends on US1 (uses PipelineConfig from US1)

### Within Each User Story

- Tests can be written in parallel with implementation (marked [P])
- Implementation tasks run sequentially within a story
- Core implementation before integration tests

### Parallel Opportunities

- T005 and T006 can run in parallel (different test files)
- T011 can run in parallel with T012 (test file vs implementation)
- T016 and T017 can run in parallel (test file vs verification)
- T018 and T019 can run in parallel (test file vs config comments)
- T020, T021, T022 can run in parallel (different concerns)

---

## Parallel Example: User Story 1

```bash
# Launch schema tests and rejection tests together:
Task: "T005 Create tests/unit/test_schema_defaults.py"
Task: "T006 Create tests/unit/test_schema_reject.py"

# Then sequentially:
Task: "T007 Create config.example.yaml"
Task: "T008 Create src/config/loader.py"
Task: "T009 Add default TTS model entries to schema"
Task: "T010 Create tests/integration/test_config_integration.py"
```

## Parallel Example: User Story 2

```bash
# Launch validator tests and validator implementation together:
Task: "T011 Create tests/unit/test_validator.py"
Task: "T012 Create src/config/validator.py"

# Then sequentially:
Task: "T013 Update loader to use validator"
Task: "T014 Add __main__ block to validator"
Task: "T015 Create tests/integration/test_validator_integration.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001–T003)
2. Complete Phase 2: Foundational schema (T004)
3. Complete Phase 3: User Story 1 (T005–T010)
4. **STOP and VALIDATE**: Run `pytest tests/ -v` and `python -m src.config.validator config.yaml`
5. At this point the pipeline has a loadable, validatable configuration file

### Incremental Delivery

1. Setup + Foundational → Schema ready
2. Add US1 → Config loads and is accessible (MVP!)
3. Add US2 → Config validates with clear error messages
4. Add US3 → Config changes take effect on reload
5. Add US4 → Egyptian dialect commitment verified
6. Add Polish → .gitignore, quickstart verification, full test suite green

### Parallel Team Strategy

With multiple developers:

1. Team completes Setup + Foundational together
2. Once Foundational is done:
   - Developer A: User Story 1 (T005–T010)
3. Once US1 is done:
   - Developer A: User Story 2 (T011–T015)
   - Developer B: User Story 3 (T016–T017) + User Story 4 (T018–T019) in parallel
4. Polish together (T020–T022)

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story is independently completable and testable
- T004 (schema.py) is the most critical task — it defines the entire data model
- Every task includes exact file paths so no ambiguity about where code goes
- Every task includes specific field names, types, defaults, and validation rules from data-model.md
- Default values come from the constitution and research.md — never invent new defaults
- The `config.example.yaml` file is version-controlled; `config.yaml` is not (it's in .gitignore)
- Commit after each task or logical group
