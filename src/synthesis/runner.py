"""Main synthesis + evaluation runner — model-by-model, per-prompt loop, fully sequential."""

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from src.config.schema import PipelineConfig
from src.synthesis.audio_utils import compute_duration
from src.synthesis.writer import (
    append_manifest_entry,
    append_failed_entry,
    append_quality_entry,
    load_existing_manifest_pairs,
    load_existing_quality_pairs,
    invalidate_stale_outputs,
)
from src.evaluation.cache import RealWERCache
from src.evaluation.evaluator import evaluate_prompt
from src.evaluation.asr_engine import ASREngine
from src.evaluation.mos_predictor import MOSPredictor

logger = logging.getLogger(__name__)


def _load_prompts(path: Path) -> list[dict]:
    if not path.exists():
        logger.error("prompts.jsonl not found at %s", path)
        return []
    prompts = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                prompts.append(json.loads(line))
            except json.JSONDecodeError:
                logger.warning("Skipping malformed line in %s", path)
    return prompts


def _synthesize_with_retry(
    tts,
    text: str,
    output_path: Path,
    max_retries: int,
) -> tuple[bool, float, str]:
    last_error = ""
    for attempt in range(1, max_retries + 1):
        try:
            synthesis_time = tts.synthesize(text, output_path)
            return True, synthesis_time, ""
        except Exception as e:
            last_error = str(e)
            logger.warning(
                "Synthesis attempt %d/%d failed for %s: %s",
                attempt, max_retries, output_path.stem, e,
            )
    return False, 0.0, last_error


def run_synthesis_eval(
    config: PipelineConfig,
    data_dir: Optional[Path] = None,
    audio_dir: Optional[Path] = None,
    tts_loader=None,
    asr_loader=None,
    mos_loader=None,
) -> dict[str, Any]:
    """Run synthesis + evaluation one model at a time to fit GPU memory."""
    start_time = time.time()
    data_dir = data_dir or Path("data")
    audio_dir = audio_dir or Path("audio")
    data_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)

    invalidate_stale_outputs(config, data_dir)

    prompts_path = data_dir / "prompts.jsonl"
    prompts = _load_prompts(prompts_path)
    if not prompts:
        logger.warning("No prompts to process")
        return {"total_prompts": 0, "total_synthesised": 0, "total_failed": 0, "total_evaluated": 0, "elapsed_seconds": 0}

    # Load shared ASR, MOS, and WER cache ONCE
    manifest_pairs = load_existing_manifest_pairs(data_dir)
    quality_pairs = load_existing_quality_pairs(data_dir)

    cache = RealWERCache(data_dir)
    cache.invalidate_if_stale(config)
    cache.load()

    if asr_loader is not None:
        asr = asr_loader(config)
    else:
        asr = ASREngine(config.asr)
        try:
            asr_device = config.asr.device or config.gpu.device
            asr.load(asr_device)
        except Exception as e:
            logger.error("ASR model failed to load: %s", e)
            return {"error": f"ASR load failed: {e}"}

    if mos_loader is not None:
        mos_predictor = mos_loader(config)
    else:
        mos_predictor = MOSPredictor(config.mos)
        mos_device = config.mos.device or config.gpu.device
        mos_predictor.load(mos_device)

    total_synthesised = 0
    total_failed = 0
    total_evaluated = 0

    # Process each model sequentially to conserve GPU memory
    for model_config in config.tts_models:
        model_name = model_config.name
        logger.info("=== Processing TTS model: %s ===", model_name)

        try:
            # 1) Load TTS model
            if tts_loader is not None:
                tts = tts_loader(config, model_config)
            else:
                from src.synthesis.tts_factory import get_tts_wrapper
                tts = get_tts_wrapper(model_config)
                tts_device = model_config.device or config.gpu.device
                tts.load(tts_device)
        except Exception as e:
            logger.error("TTS model %s failed to load: %s — skipping", model_name, e)
            total_failed += len(prompts)
            append_failed_entry({
                "id": "all",
                "model": model_name,
                "error": f"TTS load failed: {e}",
                "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }, data_dir)
            continue

        try:
            # 2) Run synthesis + evaluation for this model on all prompts
            for prompt in prompts:
                prompt_id = prompt["id"]
                text = prompt["text"]
                pair = (prompt_id, model_name)

                if pair in manifest_pairs and pair in quality_pairs:
                    continue

                if pair in manifest_pairs:
                    synth_path = audio_dir / f"{prompt_id}_{model_name}.wav"
                    if synth_path.exists() and pair not in quality_pairs:
                        prompt_with_model = {**prompt, "_current_model": model_name}
                        quality_entry = evaluate_prompt(
                            prompt_with_model, synth_path, config, asr, cache, mos_predictor
                        )
                        append_quality_entry(quality_entry, data_dir)
                        quality_pairs.add(pair)
                        total_evaluated += 1
                    continue

                output_path = audio_dir / f"{prompt_id}_{model_name}.wav"

                if config.synthesis.caching and output_path.exists() and output_path.stat().st_size > 0:
                    duration = compute_duration(output_path)
                    append_manifest_entry({
                        "id": prompt_id,
                        "model": model_name,
                        "audio_path": str(output_path),
                        "duration": duration,
                        "text": text,
                        "synthesis_time": 0.0,
                    }, data_dir)
                    manifest_pairs.add(pair)
                    total_synthesised += 1
                else:
                    success, synth_time, error = _synthesize_with_retry(
                        tts, text, output_path, config.synthesis.retries
                    )
                    if success:
                        duration = compute_duration(output_path)
                        append_manifest_entry({
                            "id": prompt_id,
                            "model": model_name,
                            "audio_path": str(output_path),
                            "duration": duration,
                            "text": text,
                            "synthesis_time": synth_time,
                        }, data_dir)
                        manifest_pairs.add(pair)
                        total_synthesised += 1
                    else:
                        append_failed_entry({
                            "id": prompt_id,
                            "model": model_name,
                            "error": error,
                            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                        }, data_dir)
                        total_failed += 1
                        continue

                if pair not in quality_pairs:
                    synth_path = audio_dir / f"{prompt_id}_{model_name}.wav"
                    prompt_with_model = {**prompt, "_current_model": model_name}
                    quality_entry = evaluate_prompt(
                        prompt_with_model, synth_path, config, asr, cache, mos_predictor
                    )
                    append_quality_entry(quality_entry, data_dir)
                    quality_pairs.add(pair)
                    total_evaluated += 1

        finally:
            # 3) ALWAYS unload this model before loading the next one
            logger.info("Model %s complete — unloading", model_name)
            tts.unload()
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                    torch.cuda.synchronize()  # ensure all CUDA ops are done
                    import gc
                    gc.collect()
            except ImportError:
                pass

    # Clean up shared components
    cache.save()
    cache.write_hash(config)

    if asr_loader is None:
        asr.unload()
    if mos_loader is None:
        mos_predictor.unload()

    elapsed = round(time.time() - start_time, 2)
    summary = {
        "total_prompts": len(prompts),
        "total_models": len(config.tts_models),
        "total_synthesised": total_synthesised,
        "total_failed": total_failed,
        "total_evaluated": total_evaluated,
        "elapsed_seconds": elapsed,
    }
    logger.info("Pipeline complete: %s", summary)
    return summary
