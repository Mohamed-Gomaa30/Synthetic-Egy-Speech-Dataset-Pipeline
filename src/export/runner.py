import json
import logging
import shutil
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)


def _load_quality_entries(quality_path: Path) -> list[dict]:
    if not quality_path.exists():
        raise FileNotFoundError(f"Quality file not found: {quality_path}")
    entries = []
    with open(quality_path, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
                entries.append(entry)
            except json.JSONDecodeError:
                logger.warning("Skipping corrupted line %d in %s", line_num, quality_path)
    return entries


def _load_prompts_lookup(prompts_path: Path) -> dict[str, dict]:
    if not prompts_path.exists():
        raise FileNotFoundError(f"Prompts file not found: {prompts_path}")
    lookup = {}
    with open(prompts_path, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
                prompt_id = entry.get("id")
                if prompt_id is not None:
                    lookup[prompt_id] = {
                        "text": entry.get("text", ""),
                        "original_audio_path": entry.get("original_audio_path", ""),
                    }
            except json.JSONDecodeError:
                logger.warning("Skipping corrupted line %d in %s", line_num, prompts_path)
    return lookup


def _load_manifest_lookup(manifest_path: Path) -> dict[tuple[str, str], dict]:
    """Load manifest entries into a lookup by (id, model)."""
    if not manifest_path.exists():
        return {}
    lookup = {}
    with open(manifest_path, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
                id_val = entry.get("id")
                model_val = entry.get("model")
                if id_val and model_val:
                    lookup[(id_val, model_val)] = entry
            except json.JSONDecodeError:
                logger.warning("Skipping corrupted line %d in %s", line_num, manifest_path)
    return lookup


def _group_by_prompt(entries: list[dict]) -> dict[str, dict[str, dict]]:
    groups: dict[str, dict[str, dict]] = {}
    for entry in entries:
        prompt_id = entry.get("id")
        model = entry.get("model")
        if prompt_id is None or model is None:
            continue
        if prompt_id not in groups:
            groups[prompt_id] = {}
        if model in groups[prompt_id]:
            logger.warning("Duplicate (id=%s, model=%s) — last occurrence wins", prompt_id, model)
        groups[prompt_id][model] = entry
    return groups


def run_export(config, data_dir: Optional[Path] = None, audio_dir: Optional[Path] = None) -> dict:
    """Export pipeline — select best model per prompt, generate per-model exports,
    model comparison, training manifest, sample subsets, and dataset info.

    Reads from data/prompts.jsonl, data/quality.jsonl, data/manifest.jsonl
    Writes per-model results, comparison report, and best selection to output_dir/
    """
    data_dir = data_dir or Path("data")
    audio_dir = audio_dir or Path("audio")
    output_dir = Path(config.export.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load data
    quality_path = data_dir / "quality.jsonl"
    prompts_path = data_dir / "prompts.jsonl"
    manifest_path = data_dir / "manifest.jsonl"

    quality_entries = _load_quality_entries(quality_path)
    prompts_lookup = _load_prompts_lookup(prompts_path)
    manifest_lookup = _load_manifest_lookup(manifest_path)
    groups = _group_by_prompt(quality_entries)

    if not groups:
        logger.warning("No quality entries found — export skipped")
        return {"status": "skipped", "reason": "no_quality_entries"}

    model_names = [m.name for m in config.tts_models]

    # 2. Import helper modules
    from src.export.comparison import build_comparison_entry
    from src.export.dataset_info import generate_dataset_info
    from src.export.samples import create_sample_subsets
    from src.export.selector import select_best
    from src.export.tables import generate_best_selection_stats, generate_per_model_comparison
    from src.export.writer import (
        write_best_selection,
        write_best_selection_csv,
        write_dataset_info,
        write_hf_metadata,
        write_model_comparison,
        write_per_model_csv,
        write_training_manifest,
    )

    # 3. Best selection per prompt (overall best)
    best_entries = []
    selection_reasons = []

    for prompt_id, entries_by_model in groups.items():
        result = select_best(list(entries_by_model.values()), model_names)
        if result and result.get("entry"):
            best = result["entry"]
            best["selection_reason"] = result.get("selection_reason", "")
            best["text"] = prompts_lookup.get(prompt_id, {}).get("text", "")
            best["original_audio_path"] = prompts_lookup.get(prompt_id, {}).get("original_audio_path", "")
            # Look up audio_path from manifest
            model = best.get("model", "")
            manifest_entry = manifest_lookup.get((prompt_id, model), {})
            best["best_audio"] = manifest_entry.get("audio_path", "")
            best_entries.append(best)
            selection_reasons.append(result.get("selection_reason", "unknown"))

    # 4. Per-model exports (folder per model)
    per_model_outputs = {}
    for model_name in model_names:
        model_dir = output_dir / model_name
        model_dir.mkdir(parents=True, exist_ok=True)

        # Collect entries for this model
        model_entries = []
        for prompt_id, entries_by_model in groups.items():
            entry = entries_by_model.get(model_name)
            if entry:
                # Add text from prompts
                entry = dict(entry)
                entry["text"] = prompts_lookup.get(prompt_id, {}).get("text", "")
                entry["original_audio_path"] = prompts_lookup.get(prompt_id, {}).get("original_audio_path", "")
                # Get audio path from manifest
                manifest_entry = manifest_lookup.get((prompt_id, model_name), {})
                entry["audio_path"] = manifest_entry.get("audio_path", "")
                model_entries.append(entry)

        # Write per-model outputs
        write_selection_fn(model_entries, model_dir)
        write_training_manifest_fn(model_entries, model_dir)

        per_model_outputs[model_name] = {
            "dir": str(model_dir),
            "count": len(model_entries),
        }

    # 5. Model comparison per prompt
    comparison_entries = []
    for prompt_id, entries_by_model in groups.items():
        prompt = prompts_lookup.get(prompt_id, {"text": "", "original_audio_path": ""})
        cmp_entry = build_comparison_entry(prompt, entries_by_model, model_names)
        cmp_entry["id"] = prompt_id
        comparison_entries.append(cmp_entry)

    # 6. Per-model stats & comparison tables
    per_model_rows = generate_per_model_comparison(quality_entries)
    best_stats_rows = generate_best_selection_stats(best_entries)

    # 7. Write main outputs
    write_best_selection(best_entries, output_dir)
    write_model_comparison(comparison_entries, output_dir)
    write_training_manifest(best_entries, output_dir)
    write_per_model_csv(per_model_rows, output_dir)
    write_best_selection_csv(best_stats_rows, output_dir)

    # 8. Sample subsets
    create_sample_subsets(
        best_entries,
        groups,
        config.export.sample_size,
        output_dir / "samples",
        audio_dir,
    )

    # 9. Create per-model sample outputs
    for model_name in model_names:
        model_samples_dir = output_dir / model_name / "samples"
        model_samples_dir.mkdir(parents=True, exist_ok=True)
        # Copy audio for each model
        for prompt_id in groups:
            model_name_key = model_name
            manifest_entry = manifest_lookup.get((prompt_id, model_name_key), {})
            audio_path = manifest_entry.get("audio_path", "")
            # Copy synthesized audio
            if audio_path and Path(audio_path).exists():
                src = Path(audio_path)
                dst = model_samples_dir / f"{prompt_id}_{model_name_key}.wav"
                try:
                    shutil.copy2(str(src), str(dst))
                except (OSError, shutil.SameFileError):
                    pass
            # Copy original (reference) audio for the prompt, if available
            orig_path = prompts_lookup.get(prompt_id, {}).get("original_audio_path", "")
            if orig_path and Path(orig_path).exists():
                src_orig = Path(orig_path)
                dst_orig = model_samples_dir / f"{prompt_id}_{model_name_key}_original.wav"
                try:
                    shutil.copy2(str(src_orig), str(dst_orig))
                except (OSError, shutil.SameFileError):
                    pass

    # 10. Dataset info
    comparison_entries_for_info = [groups[prompt_id] for prompt_id in groups]
    dataset_info = generate_dataset_info(
        best_entries,
        comparison_entries_for_info,
        quality_entries,
    )
    write_dataset_info(dataset_info, output_dir)

    # 11. Write per-model comparison summary
    comparison_summary = {
        "models": {},
        "best_selection": [],
    }
    for model_name in model_names:
        model_entries = [e for e in quality_entries if e.get("model") == model_name]
        if model_entries:
            avg_wer = sum(e.get("synth_wer", 0) or 0 for e in model_entries) / len(model_entries)
            avg_mos = sum(e.get("mos", 0) or 0 for e in model_entries) / len(model_entries)
            avg_duration = sum(e.get("duration", 0) or 0 for e in model_entries) / len(model_entries)
            comparison_summary["models"][model_name] = {
                "avg_wer": avg_wer,
                "avg_mos": avg_mos,
                "avg_duration": avg_duration,
                "count": len(model_entries),
            }

    for entry in best_entries:
        comparison_summary["best_selection"].append({
            "id": entry.get("id"),
            "model": entry.get("model"),
            "selection_reason": entry.get("selection_reason"),
            "synth_wer": entry.get("synth_wer"),
            "duration": entry.get("duration"),
            "mos": entry.get("mos"),
        })

    with open(output_dir / "model_comparison_summary.json", "w", encoding="utf-8") as f:
        json.dump(comparison_summary, f, ensure_ascii=False, indent=2)

    # 12. Write HF dataset
    hf_dir = Path("hf_dataset")
    write_hf_metadata(best_entries, hf_dir)
    logger.info("HF dataset written to %s (%d entries)", hf_dir, len(best_entries))

    # 13. Summary
    summary = {
        "total_prompts": len(groups),
        "best_selected": len(best_entries),
        "output_dir": str(output_dir),
        "per_model_outputs": per_model_outputs,
        "selection_reasons": {r: selection_reasons.count(r) for r in set(selection_reasons)} if selection_reasons else {},
        "status": "completed",
    }

    logger.info("Export complete: %s", summary)
    return summary


# Helper functions

def write_selection_fn(entries: list[dict], output_dir: Path) -> None:
    with open(output_dir / "selection.jsonl", "w", encoding="utf-8") as f:
        for entry in entries:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def write_training_manifest_fn(entries: list[dict], output_dir: Path) -> None:
    manifest = []
    for e in entries:
        manifest.append({
            "id": e.get("id"),
            "text": e.get("text"),
            "audio_path": e.get("audio_path"),
        })
    with open(output_dir / "training_manifest.jsonl", "w", encoding="utf-8") as f:
        for entry in manifest:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
