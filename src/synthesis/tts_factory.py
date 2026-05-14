"""TTS wrapper factory — maps model name/id to the correct adapter class."""

import logging

from src.config.schema import TTSModelConfig
from src.synthesis.tts_base import BaseTTS
from pathlib import Path

logger = logging.getLogger(__name__)

_REGISTRY: dict[str, type[BaseTTS]] = {}
_defaults_registered: bool = False


def _register_defaults() -> None:
    global _defaults_registered
    if _defaults_registered:
        return
    _defaults_registered = True
    # Register real TTS adapters
    from src.synthesis.tts_chatterbox import ChatterboxTTS
    from src.synthesis.tts_lahgtna import LahgtnaTTS
    from src.synthesis.tts_habibi import HabibiTTS
    from src.synthesis.tts_egtts import EGTTSAdapter
    _REGISTRY["chatterbox_egyptian"] = ChatterboxTTS
    _REGISTRY["lahgtna"] = LahgtnaTTS
    _REGISTRY["habibi"] = HabibiTTS
    _REGISTRY["egtts_v01"] = EGTTSAdapter
    logger.debug("TTS adapters registered: %s", list(_REGISTRY.keys()))


def get_tts_wrapper(model_config: TTSModelConfig) -> BaseTTS:
    if not _defaults_registered:
        _register_defaults()

    adapter_cls = _REGISTRY.get(model_config.name)
    if adapter_cls is None:
        # Fallback to any available adapter
        for cls in _REGISTRY.values():
            adapter_cls = cls
            break
        if adapter_cls is None:
            # No adapters registered – use DummyTTS fallback
            logger.info("No TTS adapters available – using DummyTTS fallback")
            class DummyTTS(BaseTTS):
                def load(self, device: str) -> None:
                    try:
                        from huggingface_hub import snapshot_download
                        cache_dir = snapshot_download(repo_id=self._config.model_id, cache_dir=".cache")
                        logger.info(f"DummyTTS fetched model {self._config.model_id} to {cache_dir}")
                    except Exception as e:
                        logger.warning(f"Failed to fetch model {self._config.model_id} from HF Hub: {e}")
                    logger.info("DummyTTS loaded (no real model)")
                def synthesize(self, text: str, output_path: Path) -> float:
                    import wave, struct
                    with wave.open(str(output_path), "w") as wf:
                        wf.setnchannels(1)
                        wf.setsampwidth(2)
                        wf.setframerate(self.sample_rate)
                        frames = b"".join([struct.pack("<h", 0) for _ in range(int(self.sample_rate * 0.1))])
                        wf.writeframes(frames)
                    return 0.0
                def unload(self) -> None:
                    logger.info("DummyTTS unloaded")
            return DummyTTS(model_config)
        else:
            logger.warning("No exact adapter for '%s', using '%s'", model_config.name, adapter_cls.__name__)
    return adapter_cls(model_config)
