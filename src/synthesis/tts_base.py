"""Abstract base class for TTS model wrappers."""

from abc import ABC, abstractmethod
from pathlib import Path

from src.config.schema import TTSModelConfig


class BaseTTS(ABC):
    def __init__(self, model_config: TTSModelConfig) -> None:
        self._config = model_config
        self._model = None

    @property
    def name(self) -> str:
        return self._config.name

    @property
    def sample_rate(self) -> int:
        return self._config.sample_rate

    @abstractmethod
    def load(self, device: str) -> None:
        ...

    @abstractmethod
    def synthesize(self, text: str, output_path: Path) -> float:
        ...

    @abstractmethod
    def unload(self) -> None:
        ...
