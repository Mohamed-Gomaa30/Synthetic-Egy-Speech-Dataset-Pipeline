"""WER normalisation for Arabic text — strip punctuation (Arabic + Latin), diacritics, unify alef variants."""

import re

from src.extraction.normalise import strip_diacritics, collapse_whitespace

_ARABIC_PUNCT_RE = re.compile(r'[،؛؟！٪]')
_LATIN_PUNCT_RE = re.compile(r'[,.!?;:\'\"()\[\]{}<>\\/_@#$%^&*+=~`|\\-]')
_ALEF_VARIANTS_RE = re.compile(r'[أإآ]')


def normalise_for_wer(text: str) -> str:
    no_arabic_punct = _ARABIC_PUNCT_RE.sub(' ', text)
    no_latin_punct = _LATIN_PUNCT_RE.sub(' ', no_arabic_punct)
    no_diacritics = strip_diacritics(no_latin_punct)
    unified_alef = _ALEF_VARIANTS_RE.sub('ا', no_diacritics)
    return collapse_whitespace(unified_alef)
