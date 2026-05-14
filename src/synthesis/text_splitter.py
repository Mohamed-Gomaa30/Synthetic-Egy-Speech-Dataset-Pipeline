"""Text splitter — split long texts at sentence-ending punctuation for TTS models with token limits."""

import re

_ARABIC_SENTENCE_END = re.compile(r'([۔؟!])')
_LATIN_SENTENCE_END = re.compile(r'([.!?])')
_WORD_RE = re.compile(r'\S+')


def _estimate_tokens(text: str) -> int:
    return len(_WORD_RE.findall(text))


def split_long_text(text: str, max_tokens: int) -> list[str]:
    if not text.strip():
        return []
    if _estimate_tokens(text) <= max_tokens:
        return [text]

    parts = _ARABIC_SENTENCE_END.split(text)
    if len(parts) <= 1:
        parts = _LATIN_SENTENCE_END.split(text)

    fragments: list[str] = []
    current = ""
    for part in parts:
        candidate = current + part
        if _estimate_tokens(candidate.strip()) > max_tokens and current.strip():
            fragments.append(current.strip())
            current = part
        else:
            current = candidate
    if current.strip():
        fragments.append(current.strip())

    final: list[str] = []
    for frag in fragments:
        if _estimate_tokens(frag) <= max_tokens:
            final.append(frag)
        else:
            words = frag.split()
            chunk = ""
            for w in words:
                candidate = (chunk + " " + w).strip() if chunk else w
                if _estimate_tokens(candidate) > max_tokens and chunk:
                    final.append(chunk)
                    chunk = w
                else:
                    chunk = candidate
            if chunk:
                final.append(chunk)

    return final if final else [text]
