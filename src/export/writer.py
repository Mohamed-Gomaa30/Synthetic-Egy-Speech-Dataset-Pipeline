import csv
import json
from pathlib import Path


def _write_jsonl(entries: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for entry in entries:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def write_best_selection(entries: list[dict], output_dir: Path) -> None:
    _write_jsonl(entries, output_dir / "best_selection.jsonl")


def write_model_comparison(entries: list[dict], output_dir: Path) -> None:
    _write_jsonl(entries, output_dir / "model_comparison.jsonl")


def write_training_manifest(best_entries: list[dict], output_dir: Path) -> None:
    manifest = []
    for e in best_entries:
        manifest.append({
            "id": e.get("id"),
            "text": e.get("text"),
            "audio_path": e.get("best_audio"),
        })
    _write_jsonl(manifest, output_dir / "training_manifest.jsonl")


def write_per_model_csv(rows: list[dict], output_dir: Path) -> None:
    tables_dir = output_dir / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    path = tables_dir / "per_model_comparison.csv"
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(rows[0].keys())
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def write_best_selection_csv(rows: list[dict], output_dir: Path) -> None:
    tables_dir = output_dir / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    path = tables_dir / "best_selection_stats.csv"
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(rows[0].keys())
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def write_dataset_info(info: dict, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "dataset_info.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)


def write_hf_metadata(best_entries: list[dict], hf_dir: Path) -> None:
    hf_dir.mkdir(parents=True, exist_ok=True)
    audio_dir = hf_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    gitattributes_path = hf_dir / ".gitattributes"
    if not gitattributes_path.exists():
        gitattributes_path.write_text("*.wav filter=lfs diff=lfs merge=lfs -text\n", encoding="utf-8")

    metadata = []
    for e in best_entries:
        entry_id = e.get("id", "")
        model = e.get("model", "")
        mcd = e.get("mcd")
        text = e.get("text", "")
        best_audio = e.get("best_audio", "")

        audio_filename = f"{entry_id}_{model}.wav"
        dst_audio = audio_dir / audio_filename
        src_audio = Path(best_audio) if best_audio else None

        if src_audio and src_audio.exists() and not dst_audio.exists():
            import shutil
            try:
                shutil.copy2(str(src_audio), str(dst_audio))
            except (OSError, shutil.SameFileError):
                audio_filename = best_audio

        metadata.append({
            "id": entry_id,
            "text": text,
            "audio_path": f"audio/{audio_filename}",
            "model": model,
            "mcd": mcd,
        })

    _write_jsonl(metadata, hf_dir / "metadata.jsonl")
