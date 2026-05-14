"""Acceptance logic — decide whether a synthetic sample passes all quality thresholds."""

from src.config.schema import PipelineConfig


def decide_acceptance(metrics: dict, config: PipelineConfig) -> bool:
    if not config.acceptance.auto_accept:
        return True

    q = config.quality
    a = config.acceptance

    if a.require_wer_check:
        synth_wer = metrics.get("synth_wer")
        if synth_wer is None:
            return False
        if synth_wer > q.max_absolute_wer:
            return False

    if a.require_degradation_check:
        wer_degradation = metrics.get("wer_degradation")
        if wer_degradation is not None and wer_degradation > q.max_wer_degradation:
            return False

    if a.require_duration_check:
        duration = metrics.get("duration")
        if duration is None:
            return False
        if duration < q.min_duration_sec or duration > q.max_duration_sec:
            return False

    if a.require_silence_check:
        silence_ratio = metrics.get("silence_ratio")
        if silence_ratio is None:
            return False
        if silence_ratio > q.max_silence_ratio:
            return False

    return True
