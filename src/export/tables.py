"""Table generation for per-model comparison and best selection statistics."""

from collections import defaultdict


def generate_per_model_comparison(quality_entries: list[dict]) -> list[dict]:
    """Aggregate per-model average metrics from all quality entries.

    Returns a list with one row per model, each containing averaged stats.
    """
    if not quality_entries:
        return []

    # Group by model
    groups: dict[str, list[dict]] = defaultdict(list)
    for entry in quality_entries:
        model = entry.get("model")
        if not model:
            continue
        groups[model].append(entry)

    rows = []
    for model, entries in sorted(groups.items()):
        total = len(entries)
        accepted = sum(1 for e in entries if e.get("accepted") is True)

        def _avg(entries, key):
            vals = [e[key] for e in entries if e.get(key) is not None]
            return round(sum(vals) / len(vals), 4) if vals else None

        row = {
            "model": model,
            "total_samples": total,
            "accepted_count": accepted,
            "accepted_rate": round(accepted / total, 4) if total else 0.0,
            "avg_synth_wer": _avg(entries, "synth_wer"),
            "avg_synth_cer": _avg(entries, "synth_cer"),
            "avg_real_wer": _avg(entries, "real_wer"),
            "avg_real_cer": _avg(entries, "real_cer"),
            "avg_duration": _avg(entries, "duration"),
            "avg_silence_ratio": _avg(entries, "silence_ratio"),
            "avg_mos": _avg(entries, "mos"),
            "avg_mcd": _avg(entries, "mcd"),
            "avg_wer_degradation": _avg(entries, "wer_degradation"),
        }
        rows.append(row)

    return rows


def generate_best_selection_stats(best_entries: list[dict]) -> list[dict]:
    """Aggregate selection reasons and basic stats for best-selected entries.

    Returns a list with one summary row per selection reason.
    """
    if not best_entries:
        return []

    from collections import Counter

    selection_counts = Counter(e.get("selection_reason", "unknown") for e in best_entries)

    rows = []
    for reason, count in sorted(selection_counts.items()):
        # Aggregate stats only for entries with this reason
        subset = [e for e in best_entries if e.get("selection_reason") == reason]

        def _avg(subset, key):
            vals = [e[key] for e in subset if e.get(key) is not None]
            return round(sum(vals) / len(vals), 4) if vals else None

        rows.append({
            "selection_reason": reason,
            "count": count,
            "avg_synth_wer": _avg(subset, "synth_wer"),
            "avg_duration": _avg(subset, "duration"),
            "avg_silence_ratio": _avg(subset, "silence_ratio"),
            "avg_mos": _avg(subset, "mos"),
        })

    return rows
