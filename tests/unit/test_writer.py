import json
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from src.extraction.writer import (
    load_existing_ids,
    generate_prompt_id,
    write_prompt_entry,
    extract_audio,
    ensure_output_dirs,
    PROMPTS_JSONL_PATH,
    AUDIO_DIR,
)


def test_generate_prompt_id_index_0():
    assert generate_prompt_id(0) == "egy_0001"


def test_generate_prompt_id_index_9():
    assert generate_prompt_id(9) == "egy_0010"


def test_generate_prompt_id_index_999():
    assert generate_prompt_id(999) == "egy_1000"


def test_generate_prompt_id_index_4():
    assert generate_prompt_id(4) == "egy_0005"


def test_load_existing_ids_file_not_exists(tmp_path):
    result = load_existing_ids(tmp_path / "nonexistent.jsonl")
    assert result == set()


def test_load_existing_ids_reads_ids(tmp_path):
    path = tmp_path / "prompts.jsonl"
    path.write_text(
        '{"id": "egy_0001", "text": "a", "original_audio_path": "x.wav"}\n'
        '{"id": "egy_0002", "text": "b", "original_audio_path": "y.wav"}\n',
        encoding="utf-8",
    )
    result = load_existing_ids(path)
    assert result == {"egy_0001", "egy_0002"}


def test_load_existing_ids_skips_malformed_line(tmp_path):
    path = tmp_path / "prompts.jsonl"
    path.write_text(
        '{"id": "egy_0001", "text": "a"}\n'
        'bad line\n'
        '{"id": "egy_0003", "text": "c"}\n',
        encoding="utf-8",
    )
    result = load_existing_ids(path)
    assert result == {"egy_0001", "egy_0003"}


def test_load_existing_ids_skips_empty_lines(tmp_path):
    path = tmp_path / "prompts.jsonl"
    path.write_text(
        '{"id": "egy_0001", "text": "a"}\n'
        '\n'
        '{"id": "egy_0002", "text": "b"}\n',
        encoding="utf-8",
    )
    result = load_existing_ids(path)
    assert result == {"egy_0001", "egy_0002"}


def test_write_prompt_entry_appends(tmp_path):
    path = tmp_path / "prompts.jsonl"
    entry1 = {"id": "egy_0001", "text": "مرحبا", "original_audio_path": "audio/originals/egy_0001.wav"}
    write_prompt_entry(path, entry1)
    entry2 = {"id": "egy_0002", "text": "عالم", "original_audio_path": "audio/originals/egy_0002.wav"}
    write_prompt_entry(path, entry2)

    lines = path.read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 2
    assert json.loads(lines[0]) == entry1
    assert json.loads(lines[1]) == entry2


def test_write_prompt_entry_valid_json(tmp_path):
    path = tmp_path / "prompts.jsonl"
    entry = {"id": "egy_0001", "text": "عايز أروح البيت", "original_audio_path": "audio/originals/egy_0001.wav"}
    write_prompt_entry(path, entry)

    parsed = json.loads(path.read_text(encoding="utf-8"))
    assert parsed["id"] == "egy_0001"
    assert parsed["text"] == "عايز أروح البيت"


def test_write_prompt_entry_preserves_arabic(tmp_path):
    path = tmp_path / "prompts.jsonl"
    entry = {"id": "egy_0001", "text": "أحمد", "original_audio_path": "x.wav"}
    write_prompt_entry(path, entry)
    content = path.read_text(encoding="utf-8")
    assert "أحمد" in content


@patch("src.extraction.writer.sf")
def test_extract_audio_writes_wav(mock_sf):
    audio_data = {"array": [0.0, 1.0], "sampling_rate": 16000}
    output_path = Path("/tmp/test_audio.wav")
    result = extract_audio(audio_data, output_path)
    assert result is True
    mock_sf.write.assert_called_once_with(str(output_path), [0.0, 1.0], 16000)


@patch("src.extraction.writer.sf")
def test_extract_audio_skips_existing_file(mock_sf, tmp_path):
    existing_file = tmp_path / "existing.wav"
    existing_file.write_text("data")
    audio_data = {"array": [0.0, 1.0], "sampling_rate": 16000}
    result = extract_audio(audio_data, existing_file)
    assert result is True
    mock_sf.write.assert_not_called()


def test_extract_audio_returns_false_for_missing_keys(tmp_path):
    output_path = tmp_path / "test.wav"
    result = extract_audio({}, output_path)
    assert result is False


@patch("src.extraction.writer.sf")
def test_extract_audio_returns_false_on_exception(mock_sf, tmp_path):
    mock_sf.write.side_effect = RuntimeError("disk full")
    output_path = tmp_path / "test.wav"
    audio_data = {"array": [0.0], "sampling_rate": 16000}
    result = extract_audio(audio_data, output_path)
    assert result is False


def test_ensure_output_dirs_creates_directories(tmp_path):
    prompts_path = tmp_path / "data" / "prompts.jsonl"
    audio_dir = tmp_path / "audio" / "originals"

    with patch("src.extraction.writer.PROMPTS_JSONL_PATH", prompts_path), \
         patch("src.extraction.writer.AUDIO_DIR", audio_dir):
        ensure_output_dirs()

    assert prompts_path.parent.exists()
    assert audio_dir.exists()
