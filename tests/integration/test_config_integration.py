import pytest
from pydantic import ValidationError

from src.config.loader import load_config
from src.config.schema import PipelineConfig


VALID_YAML = """\
source:
  dataset_id: "MohamedGomaa30/Egyptian-Speech-Audio-Text-1k"
  split: "train"
  sample_limit: null
  text_column: "text"
  audio_column: "audio"
tts_models:
  - name: "chatterbox_egyptian"
    model_id: "oddadmix/chatterbox-egyptian-v0"
    sample_rate: 24000
  - name: "lahgtna"
    model_id: "oddadmix/lahgtna-omnivoice-v2"
    sample_rate: 24000
  - name: "habibi"
    model_id: "SWivid/Habibi-TTS"
    sample_rate: 24000
  - name: "egtts_v01"
    model_id: "OmarSamir/EGTTS-V0.1"
    sample_rate: 24000
asr:
  model_id: "NAMAA-Space/EgypTalk-ASR-v2"
  batch_size: 6
  mixed_precision: false
quality:
  max_absolute_wer: 0.30
  max_wer_degradation: 0.15
  min_duration_sec: 1.0
  max_duration_sec: 30.0
  max_silence_ratio: 0.3
synthesis:
  workers: 2
  batch_size: 1
  retries: 3
  caching: true
  max_tokens: 500
acceptance:
  auto_accept: true
  require_duration_check: true
  require_silence_check: true
  require_wer_check: true
  require_degradation_check: true
gpu:
  device: "cuda"
  max_memory_gb: 14
  auto_batch_size: true
  fallback_to_cpu: true
"""


def _write_yaml(tmp_path, content):
    p = tmp_path / "config.yaml"
    p.write_text(content, encoding="utf-8")
    return str(p)


def test_load_valid_config(tmp_path):
    path = _write_yaml(tmp_path, VALID_YAML)
    config = load_config(path)
    assert isinstance(config, PipelineConfig)
    assert config.source.dataset_id == "MohamedGomaa30/Egyptian-Speech-Audio-Text-1k"
    assert len(config.tts_models) == 4
    assert config.quality.max_absolute_wer == 0.30


def test_load_missing_quality_section(tmp_path):
    yaml_content = VALID_YAML.replace("quality:\n  max_absolute_wer: 0.30\n  max_wer_degradation: 0.15\n  min_duration_sec: 1.0\n  max_duration_sec: 30.0\n  max_silence_ratio: 0.3\n", "")
    path = _write_yaml(tmp_path, yaml_content)
    with pytest.raises(SystemExit):
        load_config(path)


def test_load_syntax_error(tmp_path):
    path = _write_yaml(tmp_path, "source:\n  dataset_id: [\n  bad")
    with pytest.raises(ValueError, match="syntax error"):
        load_config(path)


def test_load_nonexistent_file():
    with pytest.raises(FileNotFoundError):
        load_config("/nonexistent/path.yaml")


def test_load_with_hf_token(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "hf_test_token_123")
    path = _write_yaml(tmp_path, VALID_YAML)
    config = load_config(path)
    assert config.hf_token is not None
    assert config.hf_token.get_secret_value() == "hf_test_token_123"
