"""Audio utilities — duration, silence ratio, resampling, WAV concatenation."""

import logging
from pathlib import Path

import numpy as np
import soundfile as sf

logger = logging.getLogger(__name__)


def compute_duration(wav_path: Path) -> float:
    info = sf.info(str(wav_path))
    return round(info.duration, 2)


def compute_silence_ratio(wav_path: Path, threshold_db: float = -40.0) -> float:
    audio, sr = sf.read(str(wav_path))
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    if len(audio) == 0:
        return 1.0
    amplitude = np.abs(audio)
    max_amp = np.max(amplitude) if np.max(amplitude) > 0 else 1.0
    threshold_linear = max_amp * (10 ** (threshold_db / 20.0))
    silent_frames = np.sum(amplitude < threshold_linear)
    ratio = silent_frames / len(audio)
    return round(float(ratio), 4)


def resample_wav(input_path: Path, output_path: Path, target_sr: int) -> Path:
    import librosa

    audio, orig_sr = librosa.load(str(input_path), sr=None, mono=True)
    if orig_sr == target_sr:
        if input_path != output_path:
            audio_out = audio
        else:
            return output_path
    else:
        audio_out = librosa.resample(audio, orig_sr=orig_sr, target_sr=target_sr)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output_path), audio_out, target_sr)
    return output_path


def concatenate_wavs(wav_paths: list[Path], output_path: Path) -> Path:
    arrays: list[np.ndarray] = []
    sr: int = 0
    for p in wav_paths:
        audio, s = sf.read(str(p))
        if sr == 0:
            sr = s
        elif s != sr:
            import librosa
            audio = librosa.resample(audio, orig_sr=s, target_sr=sr)
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        arrays.append(audio)
    if not arrays:
        raise ValueError("No WAV files to concatenate")
    combined = np.concatenate(arrays)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output_path), combined, sr)
    return output_path
