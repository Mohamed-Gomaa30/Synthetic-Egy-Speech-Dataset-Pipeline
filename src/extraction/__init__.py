"""Phase 1: Prompt Extraction — load HF dataset, normalise text, filter, write JSONL."""

from src.extraction.normalise import NormalisationResult, normalise
from src.extraction.filter import passes_arabic_filter, filter_row
from src.extraction.writer import (
    load_existing_ids,
    generate_prompt_id,
    write_prompt_entry,
    extract_audio,
    ensure_output_dirs,
)
from src.extraction.loader import extract_prompts, load_source_dataset, validate_columns
