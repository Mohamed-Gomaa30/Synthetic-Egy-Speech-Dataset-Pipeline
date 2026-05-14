"""Sample subset creation — create small curated subsets for manual QA/listening."""

import shutil
from pathlib import Path


def create_sample_subsets(
    best_entries: list[dict],
    quality_by_prompt: dict,
    sample_size: int,
    output_dir: Path,
    audio_dir: Path,
) -> None:
    """Create sample subsets for manual QA.

    Copies a small random-ish subset of the best audio files into
    output_dir/best_samples/ for manual listening and quality checks.

    Args:
        best_entries: selected best-quality entries per prompt
        quality_by_prompt: mapping prompt_id -> {model_name -> quality_entry}
        sample_size: number of best entries to include
        output_dir: directory to write sample files to
        audio_dir: root directory where audio files are stored
    """
    if not best_entries:
        return

    output_dir.mkdir(parents=True, exist_ok=True)

    # Select up to sample_size entries (just take the first N for simplicity)
    selected = best_entries[:sample_size]

    for entry in selected:
        prompt_id = entry.get("id")
        model = entry.get("model")
        if not prompt_id or not model:
            continue

        # Determine the source audio path
        # First try to use the best audio path if available
        best_audio = entry.get("best_audio", "")
        if best_audio and Path(best_audio).exists():
            src_path = Path(best_audio)
        else:
            # Fallback: construct from convention
            src_path = audio_dir / f"{prompt_id}_{model}.wav"

        if not src_path.exists():
            continue

        # Copy to output
        dst_path = output_dir / f"{prompt_id}_{model}_best.wav"
        try:
            shutil.copy2(str(src_path), str(dst_path))
        except (shutil.SameFileError, OSError):
            continue

    # Write a small metadata file for the samples
    metadata = [
        {
            "id": e.get("id"),
            "model": e.get("model"),
            "selection_reason": e.get("selection_reason"),
            "synth_wer": e.get("synth_wer"),
            "duration": e.get("duration"),
            "mos": e.get("mos"),
            "accepted": e.get("accepted"),
        }
        for e in selected
    ]

    import json
    meta_path = output_dir / "sample_metadata.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
