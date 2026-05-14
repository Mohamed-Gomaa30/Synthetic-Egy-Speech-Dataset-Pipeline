"""Synthesis writer — append manifest/failed JSONL entries, resume logic, config hash management."""

import hashlib
import json
import logging
from pathlib import Path

from src.config.schema import PipelineConfig

logger = logging.getLogger(__name__)

DATA_DIR = Path("data")
MANIFEST_FILENAME = "manifest.jsonl"
FAILED_FILENAME = "failed.jsonl"
QUALITY_FILENAME = "quality.jsonl"


def _manifest_path(data_dir: Path = DATA_DIR) -> Path:
    return data_dir / MANIFEST_FILENAME


def _failed_path(data_dir: Path = DATA_DIR) -> Path:
    return data_dir / FAILED_FILENAME


def _quality_path(data_dir: Path = DATA_DIR) -> Path:
    return data_dir / QUALITY_FILENAME


def append_manifest_entry(entry: dict, data_dir: Path = DATA_DIR) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    with open(_manifest_path(data_dir), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def append_failed_entry(entry: dict, data_dir: Path = DATA_DIR) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    with open(_failed_path(data_dir), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def append_quality_entry(entry: dict, data_dir: Path = DATA_DIR) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    with open(_quality_path(data_dir), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def load_existing_pairs(path: Path) -> set[tuple[str, str]]:
    if not path.exists():
        return set()
    pairs: set[tuple[str, str]] = set()
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
                id_val = entry.get("id")
                model_val = entry.get("model")
                if id_val and model_val:
                    pairs.add((id_val, model_val))
            except json.JSONDecodeError:
                logger.warning("Skipping malformed line in %s", path)
    return pairs


def load_existing_manifest_pairs(data_dir: Path = DATA_DIR) -> set[tuple[str, str]]:
    return load_existing_pairs(_manifest_path(data_dir))


def load_existing_quality_pairs(data_dir: Path = DATA_DIR) -> set[tuple[str, str]]:
    return load_existing_pairs(_quality_path(data_dir))


def _compute_manifest_hash(config: PipelineConfig) -> str:
    payload = json.dumps({
        "tts_models": [m.model_dump() for m in config.tts_models],
        "synthesis": config.synthesis.model_dump(),
        "gpu": config.gpu.model_dump(),
    }, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def _compute_quality_hash(config: PipelineConfig) -> str:
    payload = json.dumps({
        "tts_models": [m.model_dump() for m in config.tts_models],
        "asr": config.asr.model_dump(),
        "quality": config.quality.model_dump(),
        "acceptance": config.acceptance.model_dump(),
        "gpu": config.gpu.model_dump(),
    }, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def check_config_hash(filename: str, current_hash: str, data_dir: Path = DATA_DIR) -> bool:
    from src.evaluation.cache import load_config_hashes, save_config_hashes
    stored = load_config_hashes(data_dir)
    return stored.get(filename) != current_hash


def write_config_hash(filename: str, current_hash: str, data_dir: Path = DATA_DIR) -> None:
    from src.evaluation.cache import load_config_hashes, save_config_hashes
    hashes = load_config_hashes(data_dir)
    hashes[filename] = current_hash
    save_config_hashes(hashes, data_dir)


def invalidate_stale_outputs(config: PipelineConfig, data_dir: Path = DATA_DIR) -> None:
    manifest_hash = _compute_manifest_hash(config)
    quality_hash = _compute_quality_hash(config)

    if check_config_hash(MANIFEST_FILENAME, manifest_hash, data_dir):
        logger.warning("Config changed — resetting %s", MANIFEST_FILENAME)
        mp = _manifest_path(data_dir)
        mp.unlink(missing_ok=True)

    if check_config_hash(QUALITY_FILENAME, quality_hash, data_dir):
        logger.warning("Config changed — resetting %s", QUALITY_FILENAME)
        qp = _quality_path(data_dir)
        qp.unlink(missing_ok=True)

    write_config_hash(MANIFEST_FILENAME, manifest_hash, data_dir)
    write_config_hash(QUALITY_FILENAME, quality_hash, data_dir)
