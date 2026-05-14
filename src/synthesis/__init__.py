"""Phase 2+3: TTS Synthesis — model wrappers, text splitting, audio utilities, synthesis runner."""

from src.synthesis.tts_base import BaseTTS
from src.synthesis.tts_factory import get_tts_wrapper
from src.synthesis.text_splitter import split_long_text
from src.synthesis.audio_utils import compute_duration, compute_silence_ratio, resample_wav, concatenate_wavs
from src.synthesis.writer import (
    append_manifest_entry,
    append_failed_entry,
    append_quality_entry,
    load_existing_manifest_pairs,
    load_existing_quality_pairs,
    invalidate_stale_outputs,
)
