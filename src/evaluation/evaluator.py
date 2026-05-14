"""Per-prompt evaluation orchestrator — ASR, WER/CER, MOS, MCD, acceptance."""

import logging
from pathlib import Path
from typing import Any, Optional

from src.config.schema import PipelineConfig
from src.evaluation.asr_engine import ASREngine
from src.evaluation.cache import RealWERCache
from src.evaluation.mos_predictor import MOSPredictor
from src.evaluation.mcd import compute_mcd
from src.evaluation.wer_cer import compute_wer, compute_cer
from src.evaluation.acceptance import decide_acceptance
from src.synthesis.audio_utils import compute_duration, compute_silence_ratio

logger = logging.getLogger(__name__)


def evaluate_prompt(
    prompt: dict,
    synth_wav_path: Path,
    config: PipelineConfig,
    asr: ASREngine,
    cache: RealWERCache,
    mos: MOSPredictor,
) -> dict[str, Any]:
    prompt_id = prompt["id"]
    reference_text = prompt["text"]
    original_audio_path = Path(prompt.get("original_audio_path", ""))

    synth_transcription: Optional[str] = None
    real_transcription: Optional[str] = None
    synth_wer: Optional[float] = None
    synth_cer: Optional[float] = None
    real_wer: Optional[float] = None
    real_cer: Optional[float] = None
    wer_degradation: Optional[float] = None
    cer_degradation: Optional[float] = None
    mcd_value: Optional[float] = None

    try:
        synth_transcription = asr.transcribe_single(synth_wav_path)
    except Exception as e:
        logger.warning("ASR transcription failed for synthetic %s: %s", prompt_id, e)

    if synth_transcription is not None and synth_transcription.strip():
        synth_wer = compute_wer(reference_text, synth_transcription)
        synth_cer = compute_cer(reference_text, synth_transcription)

    cached = cache.get(prompt_id)
    if cached is not None:
        real_transcription = cached.get("transcription")
        real_wer = cached.get("wer")
        real_cer = cached.get("cer")
    elif original_audio_path.exists():
        try:
            real_transcription = asr.transcribe_single(original_audio_path)
            if real_transcription and real_transcription.strip():
                real_wer = compute_wer(reference_text, real_transcription)
                real_cer = compute_cer(reference_text, real_transcription)
                cache.set(prompt_id, {
                    "transcription": real_transcription,
                    "wer": real_wer,
                    "cer": real_cer,
                })
        except Exception as e:
            logger.warning("ASR transcription failed for original %s: %s", prompt_id, e)

    if synth_wer is not None and real_wer is not None:
        wer_degradation = round(synth_wer - real_wer, 4)
    if synth_cer is not None and real_cer is not None:
        cer_degradation = round(synth_cer - real_cer, 4)

    duration = compute_duration(synth_wav_path)
    silence_ratio = compute_silence_ratio(synth_wav_path)

    mos_score = mos.predict(synth_wav_path)
    if mos_score is None and mos._config.fallback_to_heuristic and synth_wer is not None:
        mos_score = mos.predict_heuristic(synth_wer, silence_ratio)

    if original_audio_path.exists():
        mcd_value = compute_mcd(original_audio_path, synth_wav_path)

    metrics = {
        "synth_wer": synth_wer,
        "synth_cer": synth_cer,
        "real_wer": real_wer,
        "real_cer": real_cer,
        "wer_degradation": wer_degradation,
        "cer_degradation": cer_degradation,
        "duration": duration,
        "silence_ratio": silence_ratio,
    }

    accepted = decide_acceptance(metrics, config)

    return {
        "id": prompt_id,
        "model": prompt.get("_current_model", ""),
        "synth_wer": synth_wer,
        "synth_cer": synth_cer,
        "real_wer": real_wer,
        "real_cer": real_cer,
        "wer_degradation": wer_degradation,
        "cer_degradation": cer_degradation,
        "real_transcription": real_transcription,
        "synth_transcription": synth_transcription,
        "duration": duration,
        "silence_ratio": silence_ratio,
        "mos": mos_score,
        "mcd": mcd_value,
        "accepted": accepted,
    }
