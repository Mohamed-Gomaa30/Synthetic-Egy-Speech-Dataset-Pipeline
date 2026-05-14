"""Lahgtna/OmniVoice TTS adapter."""

import gc
import logging
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from src.config.schema import TTSModelConfig
from src.synthesis.tts_base import BaseTTS

logger = logging.getLogger(__name__)


class LahgtnaTTS(BaseTTS):
    def __init__(self, model_config: TTSModelConfig) -> None:
        super().__init__(model_config)
        self._omnivoice_model = None

    def load(self, device: str) -> None:
        from omnivoice import OmniVoice
        from huggingface_hub import snapshot_download

        # Use local weights folder
        weights_dir = Path("model_weights") / "lahgtna"
        weights_dir.mkdir(parents=True, exist_ok=True)

        # Download if needed
        snapshot_download(repo_id=self._config.model_id, cache_dir=str(weights_dir))

        self._omnivoice_model = OmniVoice.from_pretrained(
            self._config.model_id, device_map=device
        )
        logger.info("Lahgtna/OmniVoice model loaded on %s", device)

    def synthesize(self, text: str, output_path: Path) -> float:
        if self._omnivoice_model is None:
            raise RuntimeError("Lahgtna model not loaded")

        start = time.time()
        results = self._omnivoice_model.generate(
            text, instruct="female"
        )
        elapsed = time.time() - start

        wav_np = np.array(results[0], dtype=np.float32) if isinstance(results, list) else np.array(results, dtype=np.float32)
        if wav_np.ndim == 0:
            wav_np = np.array([float(wav_np)])

        output_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(output_path), wav_np, self.sample_rate)

        return round(elapsed, 2)

    def unload(self) -> None:
        self._omnivoice_model = None
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except ImportError:
            pass
        logger.info("Lahgtna model unloaded")
