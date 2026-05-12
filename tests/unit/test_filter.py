from src.extraction.filter import passes_arabic_filter, filter_row, MIN_ARABIC_LETTERS
from src.extraction.normalise import NormalisationResult


def test_passes_arabic_filter_above_threshold():
    assert passes_arabic_filter(5) is True


def test_passes_arabic_filter_at_threshold():
    assert passes_arabic_filter(2) is True


def test_passes_arabic_filter_below_threshold():
    assert passes_arabic_filter(1) is False


def test_passes_arabic_filter_zero():
    assert passes_arabic_filter(0) is False


def test_passes_arabic_filter_custom_min():
    assert passes_arabic_filter(3, min_letters=3) is True
    assert passes_arabic_filter(2, min_letters=3) is False


def test_min_arabic_letters_default():
    assert MIN_ARABIC_LETTERS == 2


def test_filter_row_passes():
    result = NormalisationResult(original="مرحبا", normalised="مرحبا", arabic_letter_count=5)
    passed, reason = filter_row(result, row_index=0)
    assert passed is True
    assert reason == ""


def test_filter_row_fails():
    result = NormalisationResult(original="a", normalised="a", arabic_letter_count=0)
    passed, reason = filter_row(result, row_index=5)
    assert passed is False
    assert "Row 5" in reason
    assert "0" in reason


def test_filter_row_boundary_exactly_2_letters():
    result = NormalisationResult(original="من", normalised="من", arabic_letter_count=2)
    passed, reason = filter_row(result, row_index=0)
    assert passed is True


def test_filter_row_boundary_exactly_1_letter():
    result = NormalisationResult(original="م", normalised="م", arabic_letter_count=1)
    passed, reason = filter_row(result, row_index=0)
    assert passed is False


def test_filter_row_reason_includes_row_index():
    result = NormalisationResult(original="x", normalised="x", arabic_letter_count=0)
    _, reason = filter_row(result, row_index=42)
    assert "42" in reason
    assert "egy_0043" in reason


def test_filter_row_reason_includes_letter_count():
    result = NormalisationResult(original="a", normalised="a", arabic_letter_count=1)
    _, reason = filter_row(result, row_index=0)
    assert "1" in reason
    assert "minimum: 2" in reason
