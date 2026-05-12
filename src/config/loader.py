import os
import sys

import yaml
from pydantic import ValidationError

from src.config.schema import PipelineConfig
from src.config.validator import validate_config


def load_config(path: str = "config.yaml") -> PipelineConfig:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Configuration file not found: {path}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            contents = f.read()
    except OSError as e:
        raise FileNotFoundError(f"Configuration file not found: {path}") from e

    try:
        yaml_dict = yaml.safe_load(contents)
    except yaml.YAMLError as e:
        raise ValueError(f"Configuration file syntax error: {e}") from e

    if not isinstance(yaml_dict, dict):
        raise ValueError("Configuration file does not contain a YAML mapping (expected key-value pairs)")

    if "HF_TOKEN" in os.environ:
        yaml_dict["hf_token"] = os.environ["HF_TOKEN"]

    errors, warnings = validate_config(yaml_dict)

    for w in warnings:
        print(f"Warning: {w['message']}", file=sys.stderr)

    if errors:
        for e in errors:
            print(f"Error: {e['message']}", file=sys.stderr)
        print(f"{len(errors)} configuration errors found. Fix them and re-run.", file=sys.stderr)
        sys.exit(1)

    return PipelineConfig.model_validate(yaml_dict)
