import json
import logging
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class CheckpointState:
    file_path: str
    valid: bool = True
    completed_ids: set = field(default_factory=set)
    total_lines: int = 0
    corrupted_lines: list = field(default_factory=list)


def scan_checkpoint(file_path: str | Path) -> CheckpointState:
    path = Path(file_path)
    if not path.exists():
        return CheckpointState(file_path=str(path), valid=True, completed_ids=set())

    completed_ids = set()
    corrupted_lines = []
    total_lines = 0

    with open(path, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                entry = json.loads(stripped)
                total_lines += 1
                entry_id = entry.get("id")
                entry_model = entry.get("model")
                if entry_id is not None:
                    if entry_model is not None:
                        completed_ids.add((entry_id, entry_model))
                    else:
                        completed_ids.add(entry_id)
            except json.JSONDecodeError:
                corrupted_lines.append(line_num)

    if corrupted_lines:
        return CheckpointState(
            file_path=str(path),
            valid=False,
            completed_ids=completed_ids,
            total_lines=total_lines,
            corrupted_lines=corrupted_lines,
        )

    return CheckpointState(
        file_path=str(path),
        valid=True,
        completed_ids=completed_ids,
        total_lines=total_lines,
    )


def handle_corruption(checkpoint: CheckpointState, logger: logging.Logger) -> CheckpointState:
    if not checkpoint.valid and checkpoint.corrupted_lines:
        path = Path(checkpoint.file_path)
        logger.warning(
            "Corruption detected in %s at lines %s — deleting and re-generating",
            checkpoint.file_path,
            checkpoint.corrupted_lines,
            extra={
                "stage": None,
                "event": "corruption_detected",
                "details": {
                    "file": checkpoint.file_path,
                    "corrupted_lines": checkpoint.corrupted_lines,
                },
            },
        )
        try:
            path.unlink()
        except OSError:
            logger.error("Failed to delete corrupted file %s", checkpoint.file_path)

        return CheckpointState(file_path=checkpoint.file_path, valid=True, completed_ids=set())

    return checkpoint
