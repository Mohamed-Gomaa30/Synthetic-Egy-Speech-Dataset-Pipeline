"""EGTTS/Coqui TTS adapter.

Usage:
    config = TTSModelConfig(name="egtts_v01", model_id="OmarSamir/EGTTS-V0.1")
    tts = EGTTSAdapter(config, speaker_audio_path=Path("audio/originals/egy_0001.wav"))
    tts.load("cuda")
    tts.synthesize("صباح الخير", Path("output.wav"))
"""

import gc
import logging
import time
from pathlib import Path

# Monkey-patch missing function for coqui-tts compatibility with transformers 5.8.0
import transformers.pytorch_utils as pt_utils
if not hasattr(pt_utils, "isin_mps_friendly"):
    # The function is missing in newer transformers. Provide a minimal implementation.
    def _isin_mps_friendly(*args, **kwargs):
        # This is a minimal fallback, but the Coqui TTS code will try to call with
        # elements= and test_elements= kwargs, so we need to accept those
        if "elements" in kwargs and "test_elements" in kwargs:
            return kwargs["elements"] == kwargs["test_elements"]
        if len(args) >= 2:
            return torch.isin(args[0], args[1])
        return False
    pt_utils.isin_mps_friendly = _isin_mps_friendly

import torch

from src.config.schema import TTSModelConfig
from src.synthesis.tts_base import BaseTTS

logger = logging.getLogger(__name__)


class EGTTSAdapter(BaseTTS):
    """XTTS-based TTS adapter for Egyptian Arabic.

    Requires a reference speaker audio for voice cloning.
    The reference audio should be from the target speaker.
    """

    def __init__(self, model_config: TTSModelConfig, speaker_audio_path: Path | None = None) -> None:
        super().__init__(model_config)
        self._speaker_audio_path = speaker_audio_path
        self._model = None
        self._gpt_cond_latent = None
        self._speaker_embedding = None

    def load(self, device: str) -> None:
        from huggingface_hub import snapshot_download
        from TTS.tts.configs.xtts_config import XttsConfig
        from TTS.tts.models.xtts import Xtts

        # Use local weights folder
        weights_dir = Path("model_weights") / "egtts_v01"
        weights_dir.mkdir(parents=True, exist_ok=True)

        # Download if needed and get snapshot dir
        model_dir = snapshot_download(repo_id=self._config.model_id, cache_dir=str(weights_dir))
        model_dir = Path(model_dir)

        # Paths to config, vocab, and model files
        config_file = model_dir / "config.json"
        vocab_file = model_dir / "vocab.json"

        # Load config
        config = XttsConfig()
        config.load_json(str(config_file))

        # Initialize model from config
        self._model = Xtts.init_from_config(config)

        # Load checkpoint without DeepSpeed for faster loading
        try:
            self._model.load_checkpoint(config, checkpoint_dir=str(model_dir), use_deepspeed=False, vocab_path=str(vocab_file))
        except Exception as e:
            logger.warning("Failed to load without DeepSpeed, trying with DeepSpeed: %s", e)
            self._model.load_checkpoint(config, checkpoint_dir=str(model_dir), use_deepspeed=True, vocab_path=str(vocab_file))

        # Move to device
        self._model.to(device)

        # Compute speaker latents from reference audio
        self._compute_speaker_latents()

        logger.info("EGTTS model loaded on %s", device)

    def _compute_speaker_latents(self) -> None:
        """Compute or load speaker conditioning latents."""
        if self._speaker_audio_path and self._speaker_audio_path.exists():
            try:
                self._gpt_cond_latent, self._speaker_embedding = self._model.get_conditioning_latents(
                    audio_path=[str(self._speaker_audio_path)]
                )
                logger.info("Speaker latents computed from %s", self._speaker_audio_path)
                return
            except Exception as e:
                logger.warning("Failed to compute speaker latents from %s: %s", self._speaker_audio_path, e)

        # Try to find any available original audio
        originals_dir = Path("audio/originals")
        if originals_dir.exists():
            wavs = sorted(originals_dir.glob("*.wav"))
            if wavs:
                try:
                    self._gpt_cond_latent, self._speaker_embedding = self._model.get_conditioning_latents(
                        audio_path=[str(wavs[0])]
                    )
                    logger.info("Speaker latents computed from %s", wavs[0])
                    return
                except Exception as e:
                    logger.warning("Failed to compute speaker latents from %s: %s", wavs[0], e)

        logger.error("EGTTS: No reference speaker audio available. Cannot generate speaker latents.")

    def synthesize(self, text: str, output_path: Path) -> float:
        if self._model is None:
            raise RuntimeError("EGTTS model not loaded")

        if self._gpt_cond_latent is None or self._speaker_embedding is None:
            raise RuntimeError("EGTTS speaker latents not computed. Ensure reference audio is available.")

        import torch
        import torchaudio

        start = time.time()

        # Use lower temperature for more accurate, less random output
        # Enable sentence splitting for better prosody
        out = self._model.inference(
            text,
            "ar",
            self._gpt_cond_latent,
            self._speaker_embedding,
            temperature=0.2,  # Lower temperature for more accurate speech
            length_penalty=1.0,  # Normal length
            repetition_penalty=2.0,  # Reduce repetition
            top_k=50,  # Limit vocabulary for more coherent output
            top_p=0.9,  # Nucleus sampling
            enable_text_splitting=True,  # Better sentence handling
        )
        elapsed = time.time() - start

        wav = out["wav"]
        wav_tensor = torch.tensor(wav).unsqueeze(0)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        torchaudio.save(str(output_path), wav_tensor, self.sample_rate)

        return round(elapsed, 2)

    def unload(self) -> None:
        self._model = None
        self._gpt_cond_latent = None
        self._speaker_embedding = None
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
        logger.info("EGTTS model unloaded")
