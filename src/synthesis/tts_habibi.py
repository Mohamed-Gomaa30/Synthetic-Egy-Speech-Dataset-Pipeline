"""Habibi-TTS adapter."""

import gc
import logging
import time
from pathlib import Path
from typing import Optional

import numpy as np
import soundfile as sf

from src.config.schema import TTSModelConfig
from src.synthesis.tts_base import BaseTTS

logger = logging.getLogger(__name__)


class HabibiTTS(BaseTTS):
    def __init__(self, model_config: TTSModelConfig, ref_audio_path: Optional[Path] = None) -> None:
        super().__init__(model_config)
        self._ref_audio_path = ref_audio_path
        self._ema_model = None
        self._vocoder = None

    def load(self, device: str) -> None:
        from cached_path import cached_path
        from f5_tts.infer.utils_infer import load_model, load_vocoder
        from hydra.utils import get_class
        from omegaconf import OmegaConf
        from importlib.resources import files
        from huggingface_hub import snapshot_download

        # Use local weights folder
        weights_dir = Path("model_weights") / "habibi"
        weights_dir.mkdir(parents=True, exist_ok=True)

        # Download if needed and get the actual snapshot directory
        model_dir = snapshot_download(repo_id=self._config.model_id, cache_dir=str(weights_dir))
        model_dir = Path(model_dir)

        # Load F5TTS config
        cfg_path = str(files("f5_tts").joinpath("configs/F5TTS_v1_Base.yaml"))
        model_cfg = OmegaConf.load(cfg_path)

        # Use local checkpoint and vocab (Specialized/EGY variant per user request)
        ckpt_file = str(model_dir / "Specialized" / "EGY" / "model_100000.safetensors")
        vocab_file = str(model_dir / "Specialized" / "EGY" / "vocab.txt")

        # Resolve model class and architecture
        model_cls = get_class(f"f5_tts.model.{model_cfg.model.backbone}")
        model_arc = model_cfg.model.arch
        mel_spec_type = model_cfg.model.mel_spec.mel_spec_type

        self._ema_model = load_model(
            model_cls, model_arc, ckpt_file, mel_spec_type=mel_spec_type,
            vocab_file=vocab_file, device=device
        )
        self._vocoder = load_vocoder(mel_spec_type, is_local=False, local_path="", device=device)
        logger.info("Habibi-TTS model loaded on %s", device)

    def synthesize(self, text: str, output_path: Path) -> float:
        if self._ema_model is None or self._vocoder is None:
            raise RuntimeError("Habibi model not loaded")

        from f5_tts.infer.utils_infer import infer_process

        ref_audio = ""
        if self._ref_audio_path and self._ref_audio_path.exists():
            ref_audio = str(self._ref_audio_path)
        else:
            # Try to find any original audio to use as reference
            originals_dir = Path("audio/originals")
            if originals_dir.exists():
                wavs = sorted(originals_dir.glob("*.wav"))
                if wavs:
                    ref_audio = str(wavs[0])
                    logger.info("Habibi-TTS: using %s as reference audio", ref_audio)

        if not ref_audio:
            raise RuntimeError("Habibi-TTS requires a reference audio file but none found in audio/originals/")

        start = time.time()

        # Call infer_process with `text` as `ref_text` (F5-TTS uses ref_text for max_chars calculation)
        wav_result = infer_process(
            ref_audio,
            text,  # Use gen_text as ref_text for F5-TTS to calculate max_chars
            text,
            self._ema_model,
            self._vocoder,
        )

        elapsed = time.time() - start

        # Handle the output - it might be a list, tuple, or array
        # Extract the first element if it's a container, or use as-is if it's an array
        if isinstance(wav_result, (list, tuple)):
            # If it's a list/tuple with multiple elements, first element should be the audio array
            wav_np = None
            for item in wav_result:
                if isinstance(item, np.ndarray) and item.ndim > 0:
                    wav_np = item
                    break
                elif isinstance(item, (list, tuple)):
                    # Nested list - try to flatten
                    try:
                        wav_np = np.array(item, dtype=np.float32).flatten()
                        break
                    except ValueError:
                        pass
            if wav_np is None:
                raise RuntimeError(f"Could not extract audio from F5-TTS output: {type(wav_result)}")
        elif isinstance(wav_result, np.ndarray):
            wav_np = wav_result
        elif wav_result is None:
            raise RuntimeError("F5-TTS returned None")
        else:
            try:
                wav_np = np.array(wav_result, dtype=np.float32)
            except (TypeError, ValueError) as e:
                raise RuntimeError(f"Could not convert F5-TTS output to array: {type(wav_result)} - {e}")

        # Ensure 1D
        wav_np = np.asarray(wav_np, dtype=np.float32)
        if wav_np.ndim > 1:
            wav_np = wav_np.flatten()

        if len(wav_np) == 0:
            raise RuntimeError("Empty audio array from F5-TTS")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(output_path), wav_np, self.sample_rate)

        return round(elapsed, 2)

    def unload(self) -> None:
        self._ema_model = None
        self._vocoder = None
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except ImportError:
            pass
        logger.info("Habibi model unloaded")
