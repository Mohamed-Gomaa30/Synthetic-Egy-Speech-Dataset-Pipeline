import difflib
import sys
from typing import Optional

from pydantic import ValidationError

from src.config.schema import PipelineConfig

_VALID_TOP_LEVEL_KEYS = {"source", "tts_models", "asr", "quality", "synthesis", "acceptance", "gpu", "mos", "hf_token", "export", "orchestration"}
_REQUIRED_SECTIONS = {"source", "tts_models", "asr", "quality", "synthesis", "acceptance", "gpu"}


def validate_config(config_dict: dict, check_gpu: bool = True) -> tuple[list[dict], list[dict]]:
    errors: list[dict] = []
    warnings: list[dict] = []

    for key in config_dict:
        if key not in _VALID_TOP_LEVEL_KEYS:
            matches = difflib.get_close_matches(key, _VALID_TOP_LEVEL_KEYS, n=1, cutoff=0.6)
            suggestion = matches[0] if matches else key
            errors.append({
                "field": key,
                "value": key,
                "message": f"Unknown field '{key}' — did you mean '{suggestion}'?",
            })

    for key in _REQUIRED_SECTIONS:
        if key not in config_dict:
            errors.append({
                "field": key,
                "value": None,
                "message": f"Required section '{key}' is missing from configuration",
            })

    if "tts_models" in config_dict:
        tts_list = config_dict.get("tts_models", [])
        if len(tts_list) < 1:
            errors.append({
                "field": "tts_models",
                "value": len(tts_list),
                "message": f"At least 1 TTS model required; found {len(tts_list)}",
            })
        elif len(tts_list) > 4:
            errors.append({
                "field": "tts_models",
                "value": len(tts_list),
                "message": f"At most 4 TTS models allowed; found {len(tts_list)}",
            })
        else:
            names = [m.get("name", "") for m in tts_list if isinstance(m, dict)]
            seen: set[str] = set()
            for name in names:
                if name in seen:
                    errors.append({
                        "field": "tts_models.name",
                        "value": name,
                        "message": f"TTS model names must be unique; duplicate found: {name}",
                    })
                seen.add(name)

    gpu_cfg = config_dict.get("gpu", {})
    synthesis_cfg = config_dict.get("synthesis", {})

    if isinstance(gpu_cfg, dict):
        max_mem = gpu_cfg.get("max_memory_gb")
        if isinstance(max_mem, (int, float)) and max_mem < 8:
            errors.append({
                "field": "gpu.max_memory_gb",
                "value": max_mem,
                "message": f"GPU max_memory_gb ({max_mem}) is below minimum recommended (8 GB)",
            })
        elif isinstance(max_mem, (int, float)) and max_mem < 12:
            workers = synthesis_cfg.get("workers", 2) if isinstance(synthesis_cfg, dict) else 2
            if isinstance(workers, int) and workers > 1:
                warnings.append({
                    "field": "gpu.max_memory_gb",
                    "value": max_mem,
                    "message": f"High worker count ({workers}) with limited GPU memory ({max_mem} GB) may cause OOM",
                })

    if check_gpu and isinstance(gpu_cfg, dict) and gpu_cfg.get("device") == "cuda":
        fallback = gpu_cfg.get("fallback_to_cpu", True)
        try:
            import torch
            cuda_available = torch.cuda.is_available()
        except ImportError:
            cuda_available = False
        if not cuda_available:
            if fallback:
                warnings.append({
                    "field": "gpu.device",
                    "value": "cuda",
                    "message": "CUDA device configured but not available; falling back to CPU",
                })
            else:
                errors.append({
                    "field": "gpu.device",
                    "value": "cuda",
                    "message": "CUDA device configured but not available and fallback_to_cpu is False; cannot proceed",
                })

    try:
        PipelineConfig.model_validate(config_dict)
    except ValidationError as exc:
        for e in exc.errors():
            field_path = ".".join(str(loc) for loc in e.get("loc", []))
            errors.append({
                "field": field_path,
                "value": str(e.get("input", "")),
                "message": e["msg"],
            })

    return errors, warnings


if __name__ == "__main__":
    import yaml

    if len(sys.argv) < 2:
        print("Usage: python -m src.config.validator <config_file>", file=sys.stderr)
        sys.exit(1)

    config_path = sys.argv[1]

    if not __import__("os").path.exists(config_path):
        print(f"Configuration file not found: {config_path}", file=sys.stderr)
        sys.exit(1)

    with open(config_path, "r", encoding="utf-8") as f:
        config_dict = yaml.safe_load(f.read())

    errors, warnings = validate_config(config_dict)

    for w in warnings:
        print(f"Warning: {w['message']}", file=sys.stderr)

    for e in errors:
        print(f"Error: {e['message']}", file=sys.stderr)

    if errors:
        print(f"{len(errors)} configuration errors found. Fix them and re-run.", file=sys.stderr)
        sys.exit(1)

    param_count = 0
    for section in ["source", "asr", "quality", "synthesis", "acceptance", "gpu"]:
        if isinstance(config_dict.get(section), dict):
            param_count += len(config_dict[section])
    tts = config_dict.get("tts_models", [])
    if isinstance(tts, list):
        for m in tts:
            if isinstance(m, dict):
                param_count += len(m)

    print(f"Configuration valid: 7 sections, {len(tts_list)} TTS models, {param_count} parameters")
    sys.exit(0)
