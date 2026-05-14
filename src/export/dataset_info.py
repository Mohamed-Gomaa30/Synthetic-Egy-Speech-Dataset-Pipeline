"""Dataset info / metadata generator."""

from typing import Any


def generate_dataset_info(
    best_entries: list[dict],
    comparison_entries: list[dict],
    quality_entries: list[dict],
) -> dict[str, Any]:
    """Generate a high-level metadata summary about the exported dataset.

    Args:
        best_entries: selected best-quality entries per prompt
        comparison_entries: per-prompt comparison dicts (for overall counts)
        quality_entries: flat list of all quality entries
    """
    if not best_entries:
        return {}

    total_prompts = len(best_entries)

    # Model counts from best selection
    model_counts: dict[str, int] = {}
    accepted_count = 0
    for e in best_entries:
        model = e.get("model", "unknown")
        model_counts[model] = model_counts.get(model, 0) + 1
        if e.get("accepted") is True:
            accepted_count += 1

    # Flatten MOS scores for stats
    mos_scores = [
        e["mos"]
        for e in best_entries
        if e.get("mos") is not None
    ]
    wer_scores = [
        e["synth_wer"]
        for e in best_entries
        if e.get("synth_wer") is not None
    ]

    # Per-model acceptance rates
    all_models = set(e.get("model", "unknown") for e in quality_entries)
    per_model_acceptance: dict[str, dict] = {}
    for model in all_models:
        model_qualities = [
            e for e in quality_entries if e.get("model") == model
        ]
        total_for_model = len(model_qualities)
        accepted_for_model = sum(1 for e in model_qualities if e.get("accepted") is True)
        per_model_acceptance[model] = {
            "total": total_for_model,
            "accepted": accepted_for_model,
            "acceptance_rate": round(accepted_for_model / total_for_model, 4)
            if total_for_model > 0
            else 0.0,
        }

    return {
        "dataset_name": "Whitened Egyptian Arabic TTS Training Dataset",
        "description": (
            "High-quality synthetic speech dataset for Egyptian TTS, "
            "generated using best-of-selection from 4 TTS models."
        ),
        "total_prompts": total_prompts,
        "tts_models_used": list(model_counts.keys()),
        "best_selection_counts": model_counts,
        "overall_acceptance_rate": round(accepted_count / total_prompts, 4)
        if total_prompts > 0
        else 0.0,
        "per_model_acceptance": per_model_acceptance,
        "mean_mos": round(sum(mos_scores) / len(mos_scores), 4) if mos_scores else None,
        "mean_synth_wer": round(sum(wer_scores) / len(wer_scores), 4)
        if wer_scores
        else None,
        "quality_metrics_present": sorted(
            list(
                set().union(
                    *(set(e.keys()) for e in best_entries)
                )
            )
        )[:10],  # Sample of available keys
    }
