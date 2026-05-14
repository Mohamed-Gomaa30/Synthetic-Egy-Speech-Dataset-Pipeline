from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class StageDef:
    name: str
    runner: Callable
    prerequisites: list[str]


def _prompts_runner(config):
    from src.extraction.loader import extract_prompts
    return extract_prompts(config)


def _tts_eval_runner(config):
    from src.synthesis.runner import run_synthesis_eval
    return run_synthesis_eval(config)


def _export_runner(config):
    from src.export.runner import run_export
    return run_export(config)


STAGES = {
    "prompts": StageDef(
        name="prompts",
        runner=_prompts_runner,
        prerequisites=[],
    ),
    "tts_eval": StageDef(
        name="tts_eval",
        runner=_tts_eval_runner,
        prerequisites=["data/prompts.jsonl"],
    ),
    "export": StageDef(
        name="export",
        runner=_export_runner,
        prerequisites=["data/quality.jsonl", "data/prompts.jsonl"],
    ),
}

STAGE_ORDER = ["prompts", "tts_eval", "export"]

VALID_STAGE_NAMES = set(STAGES.keys())


def validate_stage_name(name: str) -> str:
    if name not in VALID_STAGE_NAMES:
        raise ValueError(
            f"Invalid stage name: '{name}'. Valid stages: {', '.join(STAGE_ORDER)}"
        )
    return name
