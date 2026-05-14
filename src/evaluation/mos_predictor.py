"""MOS predictor — pre-trained UTMOSv2 with heuristic fallback."""

import gc
import logging
from pathlib import Path
from typing import Optional

import numpy as np
import soundfile as sf

from src.config.schema import MOSConfig

logger = logging.getLogger(__name__)


class MOSPredictor:
    def __init__(self, config: MOSConfig) -> None:
        self._config = config
        self._model = None
        self._model_loaded = False

    @property
    def available(self) -> bool:
        return self._model_loaded

    def load(self, device: Optional[str] = None) -> bool:
        effective_device = device or self._config.device or "cpu"
        try:
            import utmosv2

            self._model = utmosv2.create_model(device=effective_device)
            self._model_loaded = True
            logger.info("UTMOSv2 MOS predictor loaded on %s", effective_device)
            return True
        except ImportError:
            logger.warning("utmosv2 not available — trying alternative load")
        except Exception as e:
            logger.warning("UTMOSv2 load failed: %s", e)

        if self._config.fallback_to_heuristic:
            logger.warning("MOS predictor unavailable — using heuristic fallback")
            self._model_loaded = False
            return False

        raise RuntimeError(
            f"MOS predictor model could not be loaded and fallback_to_heuristic is disabled. "
            f"Model ID: {self._config.model_id}"
        )

    def predict(self, wav_path: Path) -> Optional[float]:
        if not wav_path.exists():
            return None
        if self._model_loaded and self._model is not None:
            try:
                return self._predict_model(wav_path)
            except Exception as e:
                logger.warning("UTMOSv2 inference failed for %s: %s", wav_path, e)
                if self._config.fallback_to_heuristic:
                    return None
                return None
        return None

    def predict_heuristic(self, synth_wer: float, silence_ratio: float) -> float:
        raw = 5.0 - (synth_wer * 10.0) - (silence_ratio * 5.0)
        return round(max(1.0, min(5.0, raw)), 2)

    def _predict_model(self, wav_path: Path) -> float:
        audio, sr = sf.read(str(wav_path))
        if sr != 16000:
            import librosa
            audio = librosa.resample(audio, orig_sr=sr, target_sr=16000)
            sr = 16000
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        score = self._model.predict(audio, sr)
        return round(max(1.0, min(5.0, float(score))), 2)

    def unload(self) -> None:
        self._model = None
        self._model_loaded = False
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except ImportError:
            pass
        logger.info("MOS predictor unloaded")
