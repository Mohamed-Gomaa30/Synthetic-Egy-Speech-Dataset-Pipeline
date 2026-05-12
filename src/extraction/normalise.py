"""Text normalisation for Egyptian Arabic: diacritic removal, whitespace collapse, Arabic letter counting."""

import re
from dataclasses import dataclass


_DIACRITICS_RE = re.compile(r'[\u064B-\u065F\u0670]')
_WHITESPACE_RE = re.compile(r'\s+')
_ARABIC_BLOCK_RE = re.compile(r'[\u0600-\u06FF]')


@dataclass(frozen=True)
class NormalisationResult:
    original: str
    normalised: str
    arabic_letter_count: int


def strip_diacritics(text: str) -> str:
    return _DIACRITICS_RE.sub('', text)


def collapse_whitespace(text: str) -> str:
    return _WHITESPACE_RE.sub(' ', text).strip()


def count_arabic_letters(text: str) -> int:
    return len(_ARABIC_BLOCK_RE.findall(text))


def normalise(text: str) -> NormalisationResult:
    no_diacritics = strip_diacritics(text)
    collapsed = collapse_whitespace(no_diacritics)
    count = count_arabic_letters(collapsed)
    return NormalisationResult(
        original=text,
        normalised=collapsed,
        arabic_letter_count=count,
    )
