"""ASR engine wrapper for EgypTalk-ASR-v2 (NeMo FastConformer)."""

import gc
import logging
import tempfile
from pathlib import Path
from typing import Optional

from src.config.schema import ASRConfig

logger = logging.getLogger(__name__)


class ASREngine:
    def __init__(self, config: ASRConfig) -> None:
        self._config = config
        self._model = None
        self._device: Optional[str] = None

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def load(self, device: Optional[str] = None) -> None:
        try:
            from nemo.collections.asr.models import ASRModel
            effective_device = device or self._config.device or "cuda"
            self._device = effective_device
            try:
                from huggingface_hub import snapshot_download
                cache_dir = snapshot_download(repo_id=self._config.model_id)
                nemo_files = list(Path(cache_dir).glob("*.nemo"))
                if not nemo_files:
                    raise FileNotFoundError(f"No .nemo file found in HF repo {self._config.model_id}")
                self._model = ASRModel.restore_from(str(nemo_files[0]))
            except Exception as hf_err:
                logger.warning(f"Failed to load via snapshot_download. Falling back to from_pretrained: {hf_err}")
                self._model = ASRModel.from_pretrained(self._config.model_id)
            if effective_device == "cpu":
                self._model = self._model.cpu()
            logger.info("ASR model %s loaded on %s", self._config.model_id, effective_device)
        except Exception as e:
            logger.warning(f"ASR load failed, proceeding without ASR: {e}")
            self._model = None

    def transcribe(self, wav_paths: list[Path]) -> list[str]:
        if self._model is None:
            # ASR disabled or failed to load; return empty transcriptions
            return [""] * len(wav_paths)

        resampled: list[str] = []
        tmpdir = tempfile.mkdtemp(prefix="asr_16k_")

        for wp in wav_paths:
            if not wp.exists():
                logger.warning("ASR: WAV file not found: %s", wp)
                resampled.append("")
                continue

            import soundfile as sf
            info = sf.info(str(wp))
            if info.samplerate == 16000:
                resampled.append(str(wp))
            else:
                from src.synthesis.audio_utils import resample_wav
                out = Path(tmpdir) / f"asr_input_{wp.stem}.wav"
                resample_wav(wp, out, 16000)
                resampled.append(str(out))

        try:
            transcriptions = self._model.transcribe(resampled)
        except Exception as e:
            logger.error("ASR transcription failed: %s", e)
            return [""] * len(wav_paths)

        # NeMo RNNT/Hybrid models may return (hypotheses, _) tuple
        if isinstance(transcriptions, tuple):
            transcriptions = transcriptions[0]

        def _extract_text(t) -> str:
            """Extract plain text from a NeMo Hypothesis or string."""
            if isinstance(t, str):
                return t
            # NeMo Hypothesis object
            if hasattr(t, "text"):
                return t.text
            # List of hypotheses (beam search) — take first
            if isinstance(t, list) and len(t) > 0:
                return _extract_text(t[0])
            return str(t)

        if isinstance(transcriptions, list):
            return [_extract_text(t) for t in transcriptions]
        return [_extract_text(transcriptions)]

    def transcribe_single(self, wav_path: Path) -> str:
        results = self.transcribe([wav_path])
        return results[0] if results else ""

    def unload(self) -> None:
        self._model = None
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except ImportError:
            pass
        logger.info("ASR model unloaded")
