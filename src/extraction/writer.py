"""JSONL writer with resumability and audio extraction."""

import json
import logging
from pathlib import Path

import soundfile as sf

logger = logging.getLogger(__name__)

PROMPTS_JSONL_PATH = Path("data/prompts.jsonl")
AUDIO_DIR = Path("audio/originals")


def ensure_output_dirs() -> None:
    PROMPTS_JSONL_PATH.parent.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)


def load_existing_ids(path: Path = PROMPTS_JSONL_PATH) -> set[str]:
    if not path.exists():
        return set()
    ids: set[str] = set()
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
                if "id" in entry:
                    ids.add(entry["id"])
            except json.JSONDecodeError:
                logger.warning("Skipping malformed line in %s", path)
    return ids


def generate_prompt_id(row_index: int) -> str:
    return f"egy_{str(row_index + 1).zfill(4)}"


def write_prompt_entry(path: Path, entry: dict) -> None:
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def extract_audio(audio_data: dict, output_path: Path) -> bool:
    if output_path.exists():
        return True
    try:
        array = audio_data.get("array")
        sampling_rate = audio_data.get("sampling_rate")
        if array is None or sampling_rate is None:
            logger.warning("Audio data missing 'array' or 'sampling_rate' key")
            return False
        sf.write(str(output_path), array, sampling_rate)
        return True
    except Exception as e:
        logger.warning("Failed to extract audio to %s: %s", output_path, e)
        return False
