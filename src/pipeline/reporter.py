import json
from datetime import datetime, timezone
from pathlib import Path


def generate_report(run_data: dict) -> dict:
    stages = run_data.get("stages", {})
    all_completed = all(s.get("status") == "completed" for s in stages.values())
    any_failed = any(s.get("status") == "failed" for s in stages.values())

    if any_failed:
        pipeline_status = "failed"
    elif all_completed:
        pipeline_status = "completed"
    else:
        pipeline_status = "partial"

    report = {
        "pipeline_status": pipeline_status,
        "started_at": run_data.get("started_at"),
        "completed_at": run_data.get("completed_at"),
        "total_duration_sec": run_data.get("total_duration_sec", 0.0),
        "stages": stages,
    }

    return report


def write_report(report: dict, path: str | Path) -> None:
    report_path = Path(path)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)


def print_report_summary(report: dict) -> None:
    status = report.get("pipeline_status", "unknown")
    duration = report.get("total_duration_sec", 0.0)
    print(f"\nPipeline Status: {status}")
    print(f"Total Duration: {duration:.1f}s")
    print()
    print(f"{'Stage':<15} {'Status':<12} {'Samples':>8} {'Errors':>8} {'Skipped':>8} {'Duration':>10}")
    print("-" * 63)
    for stage_name, stage_data in report.get("stages", {}).items():
        print(
            f"{stage_name:<15} "
            f"{stage_data.get('status', 'unknown'):<12} "
            f"{stage_data.get('samples', 0):>8} "
            f"{stage_data.get('errors', 0):>8} "
            f"{stage_data.get('skipped', 0):>8} "
            f"{stage_data.get('duration_sec', 0.0):>9.1f}s"
        )
