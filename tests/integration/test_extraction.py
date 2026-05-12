import json
from pathlib import Path
from unittest.mock import patch, MagicMock

import numpy as np
import pytest

from src.config.schema import PipelineConfig, SourceDatasetConfig
from src.extraction.loader import extract_prompts, load_source_dataset, validate_columns


def _make_config(sample_limit=None, text_column="text", audio_column="audio"):
    return PipelineConfig(
        source=SourceDatasetConfig(
            dataset_id="test/repo",
            split="train",
            sample_limit=sample_limit,
            text_column=text_column,
            audio_column=audio_column,
        ),
    )


def _make_mock_dataset(rows):
    dataset = MagicMock()
    dataset.column_names = list(rows[0].keys()) if rows else []
    dataset.__len__ = lambda self: len(rows)
    dataset.__getitem__ = lambda self, idx: rows[idx] if isinstance(idx, int) else rows
    dataset.select = MagicMock(return_value=dataset)
    return dataset


def _arabic_row(text, idx=0):
    return {
        "text": text,
        "audio": {
            "array": np.zeros(100, dtype=np.float32),
            "sampling_rate": 16000,
            "path": f"audio_{idx}.wav",
        },
    }


@patch("src.extraction.loader.load_dataset")
def test_load_source_dataset_basic(mock_load):
    mock_ds = MagicMock()
    mock_ds.__len__ = lambda self: 100
    mock_load.return_value = mock_ds

    config = _make_config()
    result = load_source_dataset(config)
    mock_load.assert_called_once_with(
        "test/repo", split="train", token=None,
    )
    assert result == mock_ds


@patch("src.extraction.loader.load_dataset")
def test_load_source_dataset_with_sample_limit(mock_load):
    mock_ds = MagicMock()
    mock_ds.__len__ = lambda self: 100
    mock_ds.select = MagicMock(return_value=mock_ds)
    mock_load.return_value = mock_ds

    config = _make_config(sample_limit=10)
    result = load_source_dataset(config)
    mock_ds.select.assert_called_once_with(range(10))


@patch("src.extraction.loader.load_dataset")
def test_load_source_dataset_with_token(mock_load):
    mock_ds = MagicMock()
    mock_ds.__len__ = lambda self: 10
    mock_load.return_value = mock_ds

    config = PipelineConfig(
        source=SourceDatasetConfig(dataset_id="test/repo"),
        hf_token="my_token",
    )
    load_source_dataset(config)
    mock_load.assert_called_once_with(
        "test/repo", split="train", token="my_token",
    )


def test_validate_columns_passes():
    mock_ds = MagicMock()
    mock_ds.column_names = ["text", "audio", "other"]
    config = _make_config()
    validate_columns(mock_ds, config)


def test_validate_columns_missing_text():
    mock_ds = MagicMock()
    mock_ds.column_names = ["audio", "other"]
    config = _make_config(text_column="text")
    with pytest.raises(ValueError, match="Column 'text' not found"):
        validate_columns(mock_ds, config)


def test_validate_columns_missing_audio():
    mock_ds = MagicMock()
    mock_ds.column_names = ["text", "other"]
    config = _make_config(audio_column="audio")
    with pytest.raises(ValueError, match="Column 'audio' not found"):
        validate_columns(mock_ds, config)


def test_validate_columns_error_lists_available():
    mock_ds = MagicMock()
    mock_ds.column_names = ["col1", "col2"]
    config = _make_config(text_column="missing")
    with pytest.raises(ValueError, match="col1"):
        validate_columns(mock_ds, config)


@patch("src.extraction.loader.extract_audio", return_value=True)
@patch("src.extraction.loader.load_source_dataset")
@patch("src.extraction.loader.validate_columns")
def test_extract_prompts_produces_jsonl(mock_validate, mock_load, mock_extract, tmp_path):
    rows = [_arabic_row("مرحبا العالم", i) for i in range(3)]
    mock_ds = _make_mock_dataset(rows)
    mock_load.return_value = mock_ds

    jsonl_path = tmp_path / "prompts.jsonl"
    audio_dir = tmp_path / "audio" / "originals"
    audio_dir.mkdir(parents=True)

    with patch("src.extraction.loader.PROMPTS_JSONL_PATH", jsonl_path), \
         patch("src.extraction.loader.AUDIO_DIR", audio_dir):
        count = extract_prompts(_make_config())

    assert count == 3
    lines = jsonl_path.read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 3
    entry = json.loads(lines[0])
    assert entry["id"] == "egy_0001"
    assert "مرحبا" in entry["text"]
    assert entry["original_audio_path"] == "audio/originals/egy_0001.wav"


@patch("src.extraction.loader.extract_audio", return_value=True)
@patch("src.extraction.loader.load_source_dataset")
@patch("src.extraction.loader.validate_columns")
def test_extract_prompts_respects_sample_limit(mock_validate, mock_load, mock_extract, tmp_path):
    rows = [_arabic_row("مرحبا", i) for i in range(10)]
    mock_ds = _make_mock_dataset(rows)
    mock_load.return_value = mock_ds

    jsonl_path = tmp_path / "prompts.jsonl"
    audio_dir = tmp_path / "audio" / "originals"
    audio_dir.mkdir(parents=True)

    with patch("src.extraction.loader.PROMPTS_JSONL_PATH", jsonl_path), \
         patch("src.extraction.loader.AUDIO_DIR", audio_dir):
        count = extract_prompts(_make_config(sample_limit=5))

    assert count == 5


@patch("src.extraction.loader.extract_audio", return_value=True)
@patch("src.extraction.loader.load_source_dataset")
@patch("src.extraction.loader.validate_columns")
def test_extract_prompts_resumability(mock_validate, mock_load, mock_extract, tmp_path):
    rows = [_arabic_row("مرحبا", i) for i in range(4)]
    mock_ds = _make_mock_dataset(rows)
    mock_load.return_value = mock_ds

    jsonl_path = tmp_path / "prompts.jsonl"
    jsonl_path.write_text(
        '{"id": "egy_0001", "text": "a", "original_audio_path": "x.wav"}\n'
        '{"id": "egy_0002", "text": "b", "original_audio_path": "y.wav"}\n',
        encoding="utf-8",
    )
    audio_dir = tmp_path / "audio" / "originals"
    audio_dir.mkdir(parents=True)

    with patch("src.extraction.loader.PROMPTS_JSONL_PATH", jsonl_path), \
         patch("src.extraction.loader.AUDIO_DIR", audio_dir):
        count = extract_prompts(_make_config())

    assert count == 2
    lines = jsonl_path.read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 4


@patch("src.extraction.loader.extract_audio", return_value=True)
@patch("src.extraction.loader.load_source_dataset")
@patch("src.extraction.loader.validate_columns")
def test_extract_prompts_filters_no_arabic(mock_validate, mock_load, mock_extract, tmp_path):
    rows = [
        {"text": "hello world", "audio": {"array": np.zeros(100, dtype=np.float32), "sampling_rate": 16000}},
        _arabic_row("مرحبا", 1),
    ]
    mock_ds = _make_mock_dataset(rows)
    mock_load.return_value = mock_ds

    jsonl_path = tmp_path / "prompts.jsonl"
    audio_dir = tmp_path / "audio" / "originals"
    audio_dir.mkdir(parents=True)

    with patch("src.extraction.loader.PROMPTS_JSONL_PATH", jsonl_path), \
         patch("src.extraction.loader.AUDIO_DIR", audio_dir):
        count = extract_prompts(_make_config())

    assert count == 1
    lines = jsonl_path.read_text(encoding="utf-8").strip().split("\n")
    entry = json.loads(lines[0])
    assert entry["id"] == "egy_0002"


@patch("src.extraction.loader.extract_audio", return_value=True)
@patch("src.extraction.loader.load_source_dataset")
@patch("src.extraction.loader.validate_columns")
def test_extract_prompts_entries_have_required_fields(mock_validate, mock_load, mock_extract, tmp_path):
    rows = [_arabic_row("عايز أروح البيت", 0)]
    mock_ds = _make_mock_dataset(rows)
    mock_load.return_value = mock_ds

    jsonl_path = tmp_path / "prompts.jsonl"
    audio_dir = tmp_path / "audio" / "originals"
    audio_dir.mkdir(parents=True)

    with patch("src.extraction.loader.PROMPTS_JSONL_PATH", jsonl_path), \
         patch("src.extraction.loader.AUDIO_DIR", audio_dir):
        extract_prompts(_make_config())

    entry = json.loads(jsonl_path.read_text(encoding="utf-8").strip())
    assert "id" in entry
    assert "text" in entry
    assert "original_audio_path" in entry
    assert entry["id"] != ""
    assert entry["text"] != ""
    assert entry["original_audio_path"] != ""


@patch("src.extraction.loader.extract_audio", return_value=True)
@patch("src.extraction.loader.load_source_dataset")
@patch("src.extraction.loader.validate_columns")
def test_extract_prompts_returns_new_count(mock_validate, mock_load, mock_extract, tmp_path):
    rows = [_arabic_row("مرحبا", i) for i in range(3)]
    mock_ds = _make_mock_dataset(rows)
    mock_load.return_value = mock_ds

    jsonl_path = tmp_path / "prompts.jsonl"
    audio_dir = tmp_path / "audio" / "originals"
    audio_dir.mkdir(parents=True)

    with patch("src.extraction.loader.PROMPTS_JSONL_PATH", jsonl_path), \
         patch("src.extraction.loader.AUDIO_DIR", audio_dir):
        count = extract_prompts(_make_config())

    assert count == 3


@patch("src.extraction.loader.extract_audio", return_value=True)
@patch("src.extraction.loader.load_source_dataset")
@patch("src.extraction.loader.validate_columns")
def test_extract_prompts_skips_row_with_no_audio(mock_validate, mock_load, mock_extract, tmp_path):
    rows = [
        {"text": "مرحبا", "audio": None},
        _arabic_row("عالم", 1),
    ]
    mock_ds = _make_mock_dataset(rows)
    mock_load.return_value = mock_ds

    jsonl_path = tmp_path / "prompts.jsonl"
    audio_dir = tmp_path / "audio" / "originals"
    audio_dir.mkdir(parents=True)

    with patch("src.extraction.loader.PROMPTS_JSONL_PATH", jsonl_path), \
         patch("src.extraction.loader.AUDIO_DIR", audio_dir):
        count = extract_prompts(_make_config())

    assert count == 1


@patch("src.extraction.loader.extract_audio", return_value=False)
@patch("src.extraction.loader.load_source_dataset")
@patch("src.extraction.loader.validate_columns")
def test_extract_prompts_skips_row_when_audio_extraction_fails(mock_validate, mock_load, mock_extract, tmp_path):
    rows = [_arabic_row("مرحبا", 0)]
    mock_ds = _make_mock_dataset(rows)
    mock_load.return_value = mock_ds

    jsonl_path = tmp_path / "prompts.jsonl"
    audio_dir = tmp_path / "audio" / "originals"
    audio_dir.mkdir(parents=True)

    with patch("src.extraction.loader.PROMPTS_JSONL_PATH", jsonl_path), \
         patch("src.extraction.loader.AUDIO_DIR", audio_dir):
        count = extract_prompts(_make_config())

    assert count == 0
    assert not jsonl_path.exists() or jsonl_path.read_text(encoding="utf-8").strip() == ""
