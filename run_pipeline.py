#!/usr/bin/env python3
"""CLI entry point for the Egyptian TTS evaluation pipeline.

Runs extraction, synthesis, evaluation, and export stages with
resumability, structured logging, and checkpoint support.
"""

import argparse
import os
import sys
from pathlib import Path

from src.config.loader import load_config
from src.config.schema import PipelineConfig
from src.pipeline.orchestrator import run_pipeline
from src.pipeline.stages import STAGE_ORDER, validate_stage_name


def _cli_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the Egyptian TTS evaluation pipeline.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Stage order: {' -> '.join(STAGE_ORDER)}

Examples:
  %(prog)s                               # Run all stages
  %(prog)s --stage prompts               # Run only the extraction stage
  %(prog)s --stage tts_eval --force      # Force re-run synthesis & evaluation
  %(prog)s --output-dir ./results        # Override output directory
  %(prog)s --log-dir ./logs              # Override log directory
        """,
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config.yaml",
        help="Path to the configuration YAML file (default: config.yaml)",
    )
    parser.add_argument(
        "--stage",
        type=str,
        help=(
            "Run a single stage (valid names: "
            + ", ".join(STAGE_ORDER)
            + ")"
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        help="Override the output directory from config",
    )
    parser.add_argument(
        "--log-dir",
        type=str,
        help="Override the log directory from config",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-run by bypassing checkpoints",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Main CLI entry point.

    Returns:
        Exit code (0 for success, 1 for error, 2 for invalid arguments).
    """
    parser = _cli_parser()
    args = parser.parse_args(argv)

    # Validate stage name if provided
    if args.stage:
        try:
            validate_stage_name(args.stage)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        stages_to_run = [args.stage]
    else:
        stages_to_run = list(STAGE_ORDER)

    # Load and validate configuration
    try:
        config: PipelineConfig = load_config(args.config)
    except FileNotFoundError as exc:
        print(f"Error: Config file not found — {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Error: Config validation failed — {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error: Failed to load config — {exc}", file=sys.stderr)
        return 1

    # Apply CLI overrides to config
    if args.output_dir:
        config.export.output_dir = args.output_dir
    if args.log_dir:
        config.orchestration.log_dir = args.log_dir
    if args.force:
        config.orchestration.force_rerun = args.force

    # Run the pipeline
    try:
        run_pipeline(config, stages_to_run=stages_to_run, force=args.force)
    except Exception as exc:
        print(f"Error: Pipeline failed — {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
