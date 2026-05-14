"""Chatterbox Egyptian TTS adapter."""

import gc
import logging
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from huggingface_hub import snapshot_download

from src.config.schema import TTSModelConfig
from src.synthesis.tts_base import BaseTTS

logger = logging.getLogger(__name__)

# Import from the installed chatterbox package
from chatterbox.mtl_tts import ChatterboxMultilingualTTS

class ChatterboxTTS(BaseTTS):
    def __init__(self, model_config: TTSModelConfig) -> None:
        super().__init__(model_config)
        self._chatterbox_model = None

    def load(self, device: str) -> None:
        from chatterbox import ChatterboxMultilingualTTS
        from huggingface_hub import snapshot_download

        # Use local weights folder
        weights_dir = Path("model_weights") / "chatterbox_egyptian"
        weights_dir.mkdir(parents=True, exist_ok=True)

        # Download if needed
        snapshot_download(repo_id=self._config.model_id, cache_dir=str(weights_dir))

        # Load model from local weights
        self._chatterbox_model = ChatterboxMultilingualTTS.from_pretrained(device)

        # Ensure model is on the intended device
        if hasattr(self._chatterbox_model, "to"):
            self._chatterbox_model.to(device)

        logger.info("Chatterbox model loaded on %s", device)

    def synthesize(self, text: str, output_path: Path) -> float:
        if self._chatterbox_model is None:
            raise RuntimeError("Chatterbox model not loaded")

        start = time.time()
        wav = self._chatterbox_model.generate(
            text=text,
            language_id="ar",
            temperature=0.8,
            cfg_weight=0.5,
            exaggeration=0.5,
        )
        elapsed = time.time() - start

        # wav is expected to be a tensor; save through soundfile
        wav_np = wav.squeeze(0).cpu().numpy()
        if wav_np.ndim == 0:
            wav_np = np.array([float(wav_np)])

        output_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(output_path), wav_np, self._chatterbox_model.sr)

        return round(elapsed, 2)

    def unload(self) -> None:
        self._chatterbox_model = None
        gc.collect()
        try:
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
        logger.info("Chatterbox model unloaded")
