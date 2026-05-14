"""Main orchestration logic — stage ordering, checkpoint scan, stage execution."""

import json
import logging
import os
import signal
import sys
import time
from pathlib import Path
from typing import Optional

from src.config.schema import PipelineConfig
from src.pipeline.checkpoint import handle_corruption, scan_checkpoint
from src.pipeline.logging_config import setup_logging
from src.pipeline.reporter import generate_report, print_report_summary, write_report
from src.pipeline.stages import STAGE_ORDER, STAGES

logger: logging.Logger = logging.getLogger("pipeline")

_LOCK_FILE = Path(".pipeline_lock")


class PipelineRun:
    """Mutable container for a single pipeline run's state."""

    def __init__(self, config: PipelineConfig, stages_to_run: list[str], force: bool = False):
        self.config = config
        self.stages_to_run = stages_to_run
        self.force = force
        self.started_at: Optional[str] = None
        self.completed_at: Optional[str] = None
        self.total_duration_sec: float = 0.0
        self.stage_stats: dict[str, dict] = {}
        self.errors: list[str] = []
        self._lock_acquired = False


def _create_lock() -> bool:
    """Create advisory lock file. Returns True if created, False if already exists."""
    if _LOCK_FILE.exists():
        return False
    try:
        _LOCK_FILE.write_text(f"{os.getpid()}:{time.time()}", encoding="utf-8")
        return True
    except OSError:
        return False


def _remove_lock() -> None:
    try:
        _LOCK_FILE.unlink(missing_ok=True)
    except OSError:
        pass


def _handle_interrupt(signum: int, frame):
    logger.warning(
        "Interrupted by signal %d",
        signum,
        extra={"stage": None, "event": "pipeline_interrupted", "details": {"signal": signum}},
    )
    _remove_lock()
    sys.exit(1)


signal.signal(signal.SIGINT, _handle_interrupt)
signal.signal(signal.SIGTERM, _handle_interrupt)


def _log_event(event: str, stage: Optional[str] = None, details: Optional[dict] = None) -> None:
    extra = {"stage": stage, "event": event}
    if details:
        extra["details"] = details
    logger.info(event, extra=extra)


def run_pipeline(
    config: PipelineConfig,
    stages_to_run: Optional[list[str]] = None,
    force: bool = False,
) -> dict:
    """Run the pipeline for the given stages.

    Args:
        config: Validated PipelineConfig instance.
        stages_to_run: List of stage names to run. If None, runs all stages.
        force: If True, bypass checkpointing and force re-run.

    Returns:
        Pipeline report dictionary.
    """
    run = PipelineRun(config, stages_to_run or list(STAGE_ORDER), force)

    # 1. Setup logging
    log_dir = config.orchestration.log_dir
    setup_logging(log_dir, overwrite=True)

    # 2. Concurrency lock
    lock_created = _create_lock()
    if not lock_created:
        _log_event(
            "concurrency_warning",
            details={"message": "Another pipeline instance may be running (.pipeline_lock exists)"},
        )
    run._lock_acquired = lock_created

    _log_event("pipeline_start", details={"stages": run.stages_to_run, "force": force})

    start_time = time.time()
    run.started_at = _now_iso()

    # 3. Execute stages in order
    for stage_name in run.stages_to_run:
        if stage_name not in STAGES:
            _log_event(
                "invalid_stage",
                details={"stage": stage_name, "valid_stages": list(STAGE_ORDER)},
            )
            run.errors.append(f"Invalid stage: {stage_name}")
            run.stage_stats[stage_name] = {
                "status": "failed",
                "samples": 0,
                "errors": 1,
                "skipped": 0,
                "duration_sec": 0.0,
            }
            continue

        stage_def = STAGES[stage_name]
        stage_start = time.time()

        # Check prerequisites
        prereqs_ok, missing = _check_prerequisites(stage_name, config)
        if not prereqs_ok:
            _log_event(
                "prerequisite_missing",
                stage=stage_name,
                details={"missing_files": missing},
            )
            run.errors.append(f"Prerequisite missing for {stage_name}: {missing}")
            run.stage_stats[stage_name] = {
                "status": "failed",
                "samples": 0,
                "errors": 1,
                "skipped": 0,
                "duration_sec": 0.0,
            }
            continue

        # Scan checkpoints (unless force)
        skip_set: set = set()
        if not force:
            checkpoint = _scan_stage_checkpoint(stage_name, config)
            if not checkpoint.valid and checkpoint.corrupted_lines:
                checkpoint = handle_corruption(checkpoint, logger)
            if checkpoint.valid:
                skip_set = checkpoint.completed_ids

        _log_event(
            "stage_start",
            stage=stage_name,
            details={"skip_count": len(skip_set)},
        )

        # Execute stage runner
        try:
            result = stage_def.runner(config)
            stage_duration = round(time.time() - stage_start, 2)

            # Check if result contains an error field
            if isinstance(result, dict) and "error" in result:
                run.errors.append(f"Stage {stage_name} failed: {result['error']}")
                run.stage_stats[stage_name] = {
                    "status": "failed",
                    "samples": 0,
                    "errors": 1,
                    "skipped": len(skip_set),
                    "duration_sec": stage_duration,
                }
                _log_event(
                    "stage_error",
                    stage=stage_name,
                    details={"error": result["error"], "duration_sec": stage_duration},
                )
            else:
                run.stage_stats[stage_name] = {
                    "status": "completed",
                    "samples": result.get("total_prompts", result.get("total_synthesised", 0)) if isinstance(result, dict) else 0,
                    "errors": result.get("total_failed", 0) if isinstance(result, dict) else 0,
                    "skipped": len(skip_set),
                    "duration_sec": stage_duration,
                }
                _log_event(
                    "stage_complete",
                    stage=stage_name,
                    details={"duration_sec": stage_duration, "result": result},
                )
        except Exception as e:
            stage_duration = round(time.time() - stage_start, 2)
            run.errors.append(f"Stage {stage_name} failed: {e}")
            run.stage_stats[stage_name] = {
                "status": "failed",
                "samples": 0,
                "errors": 1,
                "skipped": len(skip_set),
                "duration_sec": stage_duration,
            }
            _log_event(
                "stage_error",
                stage=stage_name,
                details={"error": str(e), "duration_sec": stage_duration},
            )

    run.total_duration_sec = round(time.time() - start_time, 2)
    run.completed_at = _now_iso()

    # 4. Generate pipeline report
    run_data = {
        "started_at": run.started_at,
        "completed_at": run.completed_at,
        "total_duration_sec": run.total_duration_sec,
        "stages": run.stage_stats,
        "errors": run.errors,
    }
    report = generate_report(run_data)

    report_path = Path(config.orchestration.report_path)
    write_report(report, report_path)
    print_report_summary(report)

    _log_event("pipeline_complete", details={"duration_sec": run.total_duration_sec, "report_path": str(report_path)})

    # 5. Cleanup lock
    if run._lock_acquired:
        _remove_lock()

    return report


def _check_prerequisites(stage_name: str, config: PipelineConfig) -> tuple[bool, list[str]]:
    """Check that all prerequisite files exist. Returns (ok, missing_files)."""
    stage_def = STAGES[stage_name]
    output_dir = Path(config.export.output_dir)
    # Prerequisites are relative to the output/data directory
    missing = []
    for prereq in stage_def.prerequisites:
        # Check in both data/ and root paths
        paths_to_check = [Path(prereq), Path("data") / Path(prereq), output_dir / prereq]
        found = any(p.exists() for p in paths_to_check)
        if not found:
            missing.append(prereq)
    return len(missing) == 0, missing


def _scan_stage_checkpoint(stage_name: str, config: PipelineConfig):
    """Scan checkpoint for a given stage."""
    # Map stage names to their typical output JSONL files
    checkpoint_files = {
        "prompts": Path("data/prompts.jsonl"),
        "tts_eval": Path("data/quality.jsonl"),
        "export": Path("data/training_manifest.jsonl"),
    }
    file_path = checkpoint_files.get(stage_name, Path("data") / f"{stage_name}.jsonl")
    return scan_checkpoint(file_path)


def _now_iso() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
