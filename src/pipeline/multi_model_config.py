"""Standalone pipeline configuration with per-model output folders."""

from typing import Any

from src.config.loader import load_config as _load_config_base
from src.config.schema import PipelineConfig


def _create_per_model_config(base_config: PipelineConfig) -> dict[str, Any]:
    """Create a config dict with per-model output settings."""
    return {
        "models": [
            {
                "name": "chatterbox_egyptian",
                "model_id": "oddadmix/chatterbox-egyptian-v0",
                "output_dir": "output/chatterbox/",
                "enabled": True,
            },
            {
                "name": "lahgtna",
                "model_id": "oddadmix/lahgtna-omnivoice-v2",
                "output_dir": "output/lahgtna/",
                "enabled": True,
            },
            {
                "name": "habibi",
                "model_id": "SWivid/Habibi-TTS",
                "output_dir": "output/habibi/",
                "enabled": True,
            },
            {
                "name": "egtts_v01",
                "model_id": "OmarSamir/EGTTS-V0.1",
                "output_dir": "output/egtts/",
                "enabled": True,
            },
        ],
        "comparison": {
            "output_dir": "output/comparison/",
            "metrics": ["synth_wer", "synth_cer", "duration", "silence_ratio", "mos", "mcd"],
        },
    }


# Export convenience function
def get_per_model_config(config_path: str = "config.yaml") -> dict[str, Any]:
    return _create_per_model_config(_load_config_base(config_path))
