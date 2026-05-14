"""Run Phase 2+3: TTS Synthesis & Quality Assessment.

Usage:
    python -m src.synthesis.run            # use config.yaml
    python -m src.synthesis.run --cpu      # force CPU
    python -m src.synthesis.run --dry-run  # show config, don't run
"""

import argparse
import logging
import sys

from src.config.loader import load_config
from src.synthesis.runner import run_synthesis_eval


def main():
    parser = argparse.ArgumentParser(description="Phase 2+3: TTS Synthesis & Quality Assessment")
    parser.add_argument("--cpu", action="store_true", help="Force CPU device (override config)")
    parser.add_argument("--dry-run", action="store_true", help="Print config and exit without running")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    config = load_config()

    if args.cpu:
        config = config.model_copy(update={
            "gpu": config.gpu.model_copy(update={"device": "cpu"}),
            "asr": config.asr.model_copy(update={"device": "cpu"}),
            "mos": config.mos.model_copy(update={"device": "cpu"}),
        })

    print("=" * 60)
    print("Phase 2+3: TTS Synthesis & Quality Assessment")
    print("=" * 60)
    print(f"TTS models: {[m.name for m in config.tts_models]}")
    print(f"ASR model:  {config.asr.model_id}")
    print(f"MOS model:  {config.mos.model_id}")
    print(f"GPU device: {config.gpu.device}")
    print(f"Quality:    max_wer={config.quality.max_absolute_wer}, max_degradation={config.quality.max_wer_degradation}")
    print("=" * 60)

    if args.dry_run:
        print("Dry run — exiting.")
        sys.exit(0)

    result = run_synthesis_eval(config)
    print("\nResult:", result)

    if "error" in result:
        sys.exit(1)


if __name__ == "__main__":
    main()
