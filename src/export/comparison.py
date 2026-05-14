"""Export comparison entry builder."""

from typing import Any


def build_comparison_entry(
    prompt: dict,
    entries_by_model: dict[str, dict],
    model_names: list[str],
) -> dict[str, Any]:
    """Build a flat comparison row for a single prompt across all models.

    Produces one dictionary per prompt with nested per-model columns so it
    can be serialized to a JSONL line directly.

    Args:
        prompt: dict with at least "id", "text", "original_audio_path"
        entries_by_model: mapping model_name -> quality entry dict
        model_names: ordered list of model names to include as columns
    """
    row: dict[str, Any] = {}

    # Basic prompt info
    row["id"] = prompt.get("id", "")
    row["text"] = prompt.get("text", "")
    row["original_audio_path"] = prompt.get("original_audio_path", "")

    # Per-model metrics
    for model in model_names:
        entry = entries_by_model.get(model, {})
        prefix = f"{model}_"
        row[prefix + "synth_wer"] = entry.get("synth_wer")
        row[prefix + "synth_cer"] = entry.get("synth_cer")
        row[prefix + "real_wer"] = entry.get("real_wer")
        row[prefix + "real_cer"] = entry.get("real_cer")
        row[prefix + "wer_degradation"] = entry.get("wer_degradation")
        row[prefix + "cer_degradation"] = entry.get("cer_degradation")
        row[prefix + "duration"] = entry.get("duration")
        row[prefix + "silence_ratio"] = entry.get("silence_ratio")
        row[prefix + "mos"] = entry.get("mos")
        row[prefix + "mcd"] = entry.get("mcd")
        row[prefix + "accepted"] = entry.get("accepted")

    return row
