"""Real WER cache — read/write real_wer_cache.json with config-hash invalidation."""

import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Optional

from src.config.schema import PipelineConfig

logger = logging.getLogger(__name__)

CACHE_FILENAME = "real_wer_cache.json"
CONFIG_HASH_FILENAME = ".config_hash.json"
DATA_DIR = Path("data")


def _compute_asr_source_hash(config: PipelineConfig) -> str:
    payload = json.dumps({
        "asr": config.asr.model_dump(),
        "source": config.source.model_dump(),
    }, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def load_config_hashes(data_dir: Path = DATA_DIR) -> dict[str, str]:
    path = data_dir / CONFIG_HASH_FILENAME
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.warning("Corrupted config hash file %s: %s", path, e)
        return {}


def save_config_hashes(hashes: dict[str, str], data_dir: Path = DATA_DIR) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / CONFIG_HASH_FILENAME
    with open(path, "w", encoding="utf-8") as f:
        json.dump(hashes, f, ensure_ascii=False, indent=2)


def check_config_hash(filename: str, current_hash: str, data_dir: Path = DATA_DIR) -> bool:
    stored = load_config_hashes(data_dir)
    return stored.get(filename) != current_hash


def write_config_hash(filename: str, current_hash: str, data_dir: Path = DATA_DIR) -> None:
    hashes = load_config_hashes(data_dir)
    hashes[filename] = current_hash
    save_config_hashes(hashes, data_dir)


class RealWERCache:
    def __init__(self, data_dir: Path = DATA_DIR) -> None:
        self._data_dir = data_dir
        self._cache: dict[str, dict[str, Any]] = {}
        self._path = data_dir / CACHE_FILENAME

    def load(self) -> None:
        if not self._path.exists():
            self._cache = {}
            return
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                self._cache = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            logger.warning("Corrupted cache file %s: %s — rebuilding", self._path, e)
            self._path.unlink(missing_ok=True)
            self._cache = {}

    def save(self) -> None:
        self._data_dir.mkdir(parents=True, exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump(self._cache, f, ensure_ascii=False, indent=2)

    def get(self, prompt_id: str) -> Optional[dict]:
        return self._cache.get(prompt_id)

    def set(self, prompt_id: str, entry: dict) -> None:
        self._cache[prompt_id] = entry

    def invalidate_if_stale(self, config: PipelineConfig) -> bool:
        current_hash = _compute_asr_source_hash(config)
        is_stale = check_config_hash(CACHE_FILENAME, current_hash, self._data_dir)
        if is_stale:
            logger.warning("Config hash mismatch for %s — invalidating cache", CACHE_FILENAME)
            self._path.unlink(missing_ok=True)
            self._cache = {}
        return is_stale

    def write_hash(self, config: PipelineConfig) -> None:
        current_hash = _compute_asr_source_hash(config)
        write_config_hash(CACHE_FILENAME, current_hash, self._data_dir)
