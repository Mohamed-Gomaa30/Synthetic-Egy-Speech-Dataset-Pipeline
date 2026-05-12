"""Arabic content filter — skip rows with fewer than the minimum Arabic letters."""

from src.extraction.normalise import NormalisationResult

MIN_ARABIC_LETTERS = 2


def passes_arabic_filter(arabic_letter_count: int, min_letters: int = MIN_ARABIC_LETTERS) -> bool:
    return arabic_letter_count >= min_letters


def filter_row(normalisation_result: NormalisationResult, row_index: int) -> tuple[bool, str]:
    if passes_arabic_filter(normalisation_result.arabic_letter_count):
        return True, ""
    reason = (
        f"Row {row_index} (id=egy_{str(row_index + 1).zfill(4)}) filtered: "
        f"text contains only {normalisation_result.arabic_letter_count} Arabic letter(s) (minimum: {MIN_ARABIC_LETTERS})"
    )
    return False, reason
