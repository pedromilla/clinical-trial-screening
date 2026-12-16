"""Offset-preserving normalization, sentence/clause segmentation and negation context."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Iterable


def _fold(ch: str) -> str:
    low = ch.lower()
    if len(low) != 1:
        low = ch
    base = unicodedata.normalize("NFD", low)[0]
    return base if base.isascii() or base.isalnum() else low


def normalize(text: str) -> str:
    """Lowercase and strip accents character by character so offsets stay aligned."""
    out = "".join(_fold(c) for c in text)
    assert len(out) == len(text)
    return out


@dataclass(frozen=True)
class Span:
    """A slice of the protected text with its normalized form."""

    start: int
    end: int
    text: str
    norm: str


_SENT_BOUNDARY = re.compile(r"(?<=[.!?;])\s+(?=[A-ZÁÉÍÓÚÑ¿\[(\d])|\n+")


def sentences(text: str) -> list[Span]:
    """Split into sentences; decimals like 8.4 are not boundaries (no whitespace after the dot)."""
    norm = normalize(text)
    spans, start = [], 0
    for m in _SENT_BOUNDARY.finditer(text):
        if m.start() > start:
            spans.append(Span(start, m.start(), text[start : m.start()], norm[start : m.start()]))
        start = m.end()
    if start < len(text):
        spans.append(Span(start, len(text), text[start:], norm[start:]))
    return [s for s in spans if s.text.strip()]


def find_terms(norm: str, terms: Iterable[str]) -> list[tuple[int, int, str]]:
    """Find lexicon terms (already normalized) with word boundaries, longest-first, non-overlapping."""
    hits: list[tuple[int, int, str]] = []
    taken: list[tuple[int, int]] = []
    for term in sorted(set(terms), key=len, reverse=True):
        pat = r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])"
        for m in re.finditer(pat, norm):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            hits.append((m.start(), m.end(), term))
            taken.append((m.start(), m.end()))
    return sorted(hits)


def has_any(norm: str, terms: Iterable[str]) -> bool:
    """True if any lexicon term appears with word boundaries."""
    return bool(find_terms(norm, terms))


def clause_bounds(norm: str, pos: int, breakers: Iterable[str]) -> tuple[int, int]:
    """Clause around `pos`, delimited by commas, colons-led lists, and scope breakers."""
    left, right = 0, len(norm)
    for b in list(breakers) + [", "]:
        i = norm.rfind(b, 0, pos)
        if i != -1:
            left = max(left, i + len(b))
        j = norm.find(b, pos)
        if j != -1:
            right = min(right, j)
    return left, right


def context(norm: str, start: int, end: int, breakers: Iterable[str], window: int = 6) -> tuple[str, str]:
    """Return (pre, post) text of the clause around a term, limited to `window` tokens each side."""
    left, right = clause_bounds(norm, start, breakers)
    pre_tokens = norm[left:start].split()[-window:]
    post_tokens = norm[end:right].split()[:window]
    return " ".join(pre_tokens), " ".join(post_tokens)


def negated(pre: str, post: str, pre_triggers: Iterable[str], post_triggers: Iterable[str]) -> bool:
    """Pre-trigger in the clause before the term, or a post-trigger right after it ('negativo', ': no')."""
    if has_any(pre, pre_triggers):
        return True
    if re.match(r"^\s*:\s*(no|negativo|negativa)\b", post):
        return True
    head = " ".join(post.split()[:3])
    return has_any(head, [t for t in post_triggers if not t.startswith(":")])
