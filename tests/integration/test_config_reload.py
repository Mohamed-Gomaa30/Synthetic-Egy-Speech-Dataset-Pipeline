from src.config.loader import load_config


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


def test_reload_reflects_quality_change(tmp_path):
    path = _write_yaml(tmp_path, VALID_YAML)
    config1 = load_config(path)
    assert config1.quality.max_absolute_wer == 0.30

    modified = VALID_YAML.replace("max_absolute_wer: 0.30", "max_absolute_wer: 0.35")
    path = _write_yaml(tmp_path, modified)
    config2 = load_config(path)
    assert config2.quality.max_absolute_wer == 0.35


def test_reload_sample_limit_to_none(tmp_path):
    yaml_with_limit = VALID_YAML.replace("sample_limit: null", "sample_limit: 10")
    path = _write_yaml(tmp_path, yaml_with_limit)
    config1 = load_config(path)
    assert config1.source.sample_limit == 10

    path = _write_yaml(tmp_path, VALID_YAML)
    config2 = load_config(path)
    assert config2.source.sample_limit is None


def test_reload_tts_model_id_change(tmp_path):
    path = _write_yaml(tmp_path, VALID_YAML)
    config1 = load_config(path)

    modified = VALID_YAML.replace("oddadmix/chatterbox-egyptian-v0", "org/new-chatterbox")
    path = _write_yaml(tmp_path, modified)
    config2 = load_config(path)
    assert any(m.model_id == "org/new-chatterbox" for m in config2.tts_models)


def test_reload_gpu_device_change(tmp_path):
    modified = VALID_YAML.replace('device: "cuda"', 'device: "cpu"')
    path = _write_yaml(tmp_path, modified)
    config = load_config(path)
    assert config.gpu.device == "cpu"
