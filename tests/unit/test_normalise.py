from src.extraction.normalise import (
    NormalisationResult,
    strip_diacritics,
    collapse_whitespace,
    count_arabic_letters,
    normalise,
)


def test_strip_diacritics_removes_fatha():
    text = "كَتَبَ"
    assert strip_diacritics(text) == "كتب"


def test_strip_diacritics_removes_damma():
    text = "كُتُبُ"
    assert strip_diacritics(text) == "كتب"


def test_strip_diacritics_removes_kasra():
    text = "كِتَابٍ"
    assert strip_diacritics(text) == "كتاب"


def test_strip_diacritics_removes_shadda():
    text = "قُرْآنٌ"
    assert strip_diacritics(text) == "قرآن"


def test_strip_diacritics_removes_superscript_alef():
    text = "قرآ\u0670ن"
    assert strip_diacritics(text) == "قرآن"


def test_strip_diacritics_preserves_base_letters():
    text = "مرحبا العالم"
    assert strip_diacritics(text) == "مرحبا العالم"


def test_strip_diacritics_preserves_alef_variants():
    text = "أحمد إسلام ايه"
    assert strip_diacritics(text) == "أحمد إسلام ايه"


def test_strip_diacritics_preserves_hamza_on_alef():
    text = "قرأ"
    assert strip_diacritics(text) == "قرأ"


def test_strip_diacritics_no_diacritics():
    text = "السلام عليكم"
    assert strip_diacritics(text) == "السلام عليكم"


def test_collapse_whitespace_multiple_spaces():
    assert collapse_whitespace("hello   world") == "hello world"


def test_collapse_whitespace_leading_trailing():
    assert collapse_whitespace("  hello world  ") == "hello world"


def test_collapse_whitespace_tabs_and_newlines():
    assert collapse_whitespace("hello\t\nworld") == "hello world"


def test_collapse_whitespace_multiple_whitespace_types():
    assert collapse_whitespace("  a  \t  b  \n  c  ") == "a b c"


def test_collapse_whitespace_single_space():
    assert collapse_whitespace("hello world") == "hello world"


def test_collapse_whitespace_empty_string():
    assert collapse_whitespace("") == ""


def test_count_arabic_letters_basic():
    assert count_arabic_letters("مرحبا") == 5


def test_count_arabic_letters_mixed():
    assert count_arabic_letters("hello مرحبا world") == 5


def test_count_arabic_letters_no_arabic():
    assert count_arabic_letters("hello world") == 0


def test_count_arabic_letters_empty():
    assert count_arabic_letters("") == 0


def test_count_arabic_letters_digits_and_symbols():
    assert count_arabic_letters("123 !@#") == 0


def test_count_arabic_letters_with_diacritics_included():
    assert count_arabic_letters("كَتَبَ") == 6


def test_count_arabic_letters_after_normalise():
    result = normalise("كَتَبَ")
    assert count_arabic_letters(result.normalised) == 3


def test_normalise_returns_correct_result():
    text = "  كَتَبَ  أحمد  إسلامًا  "
    result = normalise(text)
    assert isinstance(result, NormalisationResult)
    assert result.original == text
    assert result.normalised == "كتب أحمد إسلاما"
    assert result.arabic_letter_count > 0


def test_normalise_mixed_arabic_latin():
    text = "  راح  الـ bank  "
    result = normalise(text)
    assert result.normalised == "راح الـ bank"
    assert result.arabic_letter_count >= 3


def test_normalise_empty_string():
    result = normalise("")
    assert result.original == ""
    assert result.normalised == ""
    assert result.arabic_letter_count == 0


def test_normalise_preserves_alef_variants():
    text = "أحمد إسلام ايه"
    result = normalise(text)
    assert "أ" in result.normalised
    assert "إ" in result.normalised
    assert "ا" in result.normalised


def test_normalise_strips_diacritics_and_whitespace():
    text = "  السَّلامُ  عَلَيْكُمْ  "
    result = normalise(text)
    assert result.normalised == "السلام عليكم"
