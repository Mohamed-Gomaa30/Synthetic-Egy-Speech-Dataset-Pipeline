"""Mel Cepstral Distortion (MCD) computation via pymcd."""

import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def compute_mcd(original_path: Path, synth_path: Path) -> Optional[float]:
    if not original_path.exists():
        return None
    if not synth_path.exists():
        return None

    try:
        from pymcd.mcd import Calculate_MCD
    except ImportError:
        logger.warning("pymcd not available — MCD computation skipped")
        return None

    try:
        from src.synthesis.audio_utils import resample_wav
        import tempfile

        tmpdir = tempfile.mkdtemp(prefix="mcd_16k_")
        orig_16k = Path(tmpdir) / f"orig_{original_path.stem}.wav"
        synth_16k = Path(tmpdir) / f"synth_{synth_path.stem}.wav"

        resample_wav(original_path, orig_16k, 16000)
        resample_wav(synth_path, synth_16k, 16000)

        mcd_tool = Calculate_MCD(MCD_mode="dtw")
        mcd_value = mcd_tool.calculate_mcd(str(orig_16k), str(synth_16k))

        if isinstance(mcd_value, (int, float)):
            return round(float(mcd_value), 2)
        return None

    except Exception as e:
        logger.warning("MCD computation failed for %s vs %s: %s", original_path, synth_path, e)
        return None
