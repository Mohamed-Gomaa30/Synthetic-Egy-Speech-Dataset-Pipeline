"""Dataset loader and extraction orchestrator."""

import logging
import sys

from datasets import Dataset, load_dataset

from src.config.schema import PipelineConfig
from src.extraction.filter import filter_row
from src.extraction.normalise import normalise
from src.extraction.writer import (
    AUDIO_DIR,
    PROMPTS_JSONL_PATH,
    ensure_output_dirs,
    extract_audio,
    generate_prompt_id,
    load_existing_ids,
    write_prompt_entry,
)

logger = logging.getLogger(__name__)


def load_source_dataset(config: PipelineConfig) -> Dataset:
    token = config.hf_token.get_secret_value() if config.hf_token else None
    cache_dir = config.source.cache_dir
    
    # Check if dataset exists in cache
    from pathlib import Path
    cache_path = Path(cache_dir) / config.source.dataset_id.replace("/", "_") / config.source.split
    
    if cache_path.exists() and any(cache_path.iterdir()):
        logger.info(f"Loading dataset from local cache: {cache_path}")
        ds = load_dataset(
            str(cache_path),
            split=config.source.split,
            token=token
        )
    else:
        logger.info(f"Downloading dataset from HF: {config.source.dataset_id}")
        ds = load_dataset(
            config.source.dataset_id, 
            split=config.source.split, 
            token=token,
            cache_dir=cache_dir
        )
    
    if config.source.sample_limit is not None:
        limit = min(config.source.sample_limit, len(ds))
        ds = ds.select(range(limit))
    return ds


def validate_columns(dataset: Dataset, config: PipelineConfig) -> None:
    columns = dataset.column_names
    if config.source.text_column not in columns:
        raise ValueError(
            f"Column '{config.source.text_column}' not found in dataset. "
            f"Available columns: {columns}"
        )
    if config.source.audio_column not in columns:
        raise ValueError(
            f"Column '{config.source.audio_column}' not found in dataset. "
            f"Available columns: {columns}"
        )


def extract_prompts(config: PipelineConfig) -> int:
    ensure_output_dirs()

    dataset = load_source_dataset(config)
    validate_columns(dataset, config)

    existing_ids = load_existing_ids(PROMPTS_JSONL_PATH)
    new_count = 0

    limit = config.source.sample_limit or len(dataset)
    for row_index in range(min(limit, len(dataset))):
        row = dataset[row_index]
        prompt_id = generate_prompt_id(row_index)

        if prompt_id in existing_ids:
            continue

        raw_text = row.get(config.source.text_column, "")
        if not isinstance(raw_text, str):
            raw_text = str(raw_text)

        result = normalise(raw_text)
        passed, reason = filter_row(result, row_index)
        if not passed:
            logger.warning(reason)
            continue

        audio_data = row.get(config.source.audio_column)
        if audio_data is None:
            logger.warning(
                "Row %d (id=%s): audio entry is empty or corrupted, skipping",
                row_index, prompt_id,
            )
            continue

        audio_path = AUDIO_DIR / f"{prompt_id}.wav"
        if not extract_audio(audio_data, audio_path):
            logger.warning(
                "Row %d (id=%s): audio extraction failed, skipping",
                row_index, prompt_id,
            )
            continue

        entry = {
            "id": prompt_id,
            "text": result.normalised,
            "original_audio_path": f"audio/originals/{prompt_id}.wav",
        }
        write_prompt_entry(PROMPTS_JSONL_PATH, entry)
        new_count += 1

    logger.info("Extraction complete: %d new entries written", new_count)
    return new_count


if __name__ == "__main__":
    from src.config.loader import load_config

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    config = load_config()
    count = extract_prompts(config)
    print(f"Extracted {count} new prompts")
