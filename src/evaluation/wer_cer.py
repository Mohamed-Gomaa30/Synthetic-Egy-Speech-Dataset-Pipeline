"""WER and CER computation using jiwer with Arabic normalisation."""

import jiwer

from src.evaluation.normalise_wer import normalise_for_wer


def compute_wer(reference: str, hypothesis: str) -> float:
    ref_norm = normalise_for_wer(reference)
    hyp_norm = normalise_for_wer(hypothesis)
    if not ref_norm:
        return 1.0 if hyp_norm else 0.0
    try:
        score = jiwer.wer(ref_norm, hyp_norm)
        return max(0.0, min(1.0, score))
    except Exception:
        return 1.0


def compute_cer(reference: str, hypothesis: str) -> float:
    ref_norm = normalise_for_wer(reference)
    hyp_norm = normalise_for_wer(hypothesis)
    if not ref_norm:
        return 1.0 if hyp_norm else 0.0
    try:
        score = jiwer.cer(ref_norm, hyp_norm)
        return max(0.0, min(1.0, score))
    except Exception:
        return 1.0
