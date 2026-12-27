"""Bound local model inputs without dropping the rest of a paragraph."""

from __future__ import annotations

import re
from collections.abc import Iterator

# Only split ASCII punctuation at whitespace. Keep decimals, domains, initials
# and common titles together. CJK full stops often have no following space.
_CLOSE = r"""["'”’»）)\]」』】》〉]*"""
_END = re.compile(rf"(?:[。！？｡]+|[.!?؟।]+(?={_CLOSE}(?:\s|$))){_CLOSE}")
_ABBREV = re.compile(r"(?:\b(?:mr|mrs|ms|dr|prof|sr|jr|vs|fig|no|st)|\b[A-Za-z]|e\.g|i\.e)\.$", re.I)
_CLAUSE = re.compile(r"[,;:，；、：](?!\d)")
_SPACE = re.compile(r"\s+")
_LINE_BREAK = re.compile(r"(\r\n?|\n)")
_COMPACT = {"Hans", "Hant", "Jpan", "Thai", "Laoo", "Khmr", "Mymr"}


def _sentences(text: str) -> Iterator[str]:
    start = 0
    for match in _END.finditer(text):
        end = match.end()
        if match[0] == "." and _ABBREV.search(text[max(0, end - 8):end]):
            continue
        yield text[start:end]
        start = end
    if start < len(text):
        yield text[start:]


def _cut(text: str, limit: int) -> int:
    """Prefer a clause or word boundary near the limit, including for retries."""
    for pattern in (_CLAUSE, _SPACE):
        matches = list(pattern.finditer(text, max(1, limit // 2), limit + 1))
        if matches:
            m = matches[-1]
            return min(limit, m.start() if pattern is _SPACE else m.end())
    return limit


def _bounded(text: str, max_bytes: int) -> Iterator[str]:
    while len(text.encode("utf-8")) > max_bytes:
        limit = len(text.encode("utf-8")[:max_bytes].decode("utf-8", errors="ignore"))
        end = _cut(text, limit)
        yield text[:end]
        text = text[end:]
    if text:
        yield text


def _separate_spaces(text: str) -> Iterator[str]:
    """Whitespace is layout and must never be sent to a model by itself."""
    body = text.strip()
    if not body:
        if text:
            yield text
        return
    start = len(text) - len(text.lstrip())
    if start:
        yield text[:start]
    yield body
    if start + len(body) < len(text):
        yield text[start + len(body):]


def bisect(text: str) -> list[str]:
    """Split a segment that exhausted the decoder, retaining its separator."""
    if len(text) < 2:
        raise RuntimeError("NLLB reached its output limit. Try a shorter text.")
    cut = _cut(text, len(text) // 2)
    return [*_separate_spaces(text[:cut]), *_separate_spaces(text[cut:])]


def nllb_segments(text: str, target: str) -> Iterator[str]:
    """A short sentence is a cache unit. Limit even unpunctuated input."""
    spaced = target.rsplit("_", 1)[-1] not in _COMPACT
    for line in _LINE_BREAK.split(text):
        for i, sentence in enumerate(_sentences(line)):
            if i and spaced and not sentence[0].isspace():
                yield " "
            for part in _bounded(sentence, 384):
                yield from _separate_spaces(part)


def prompt_segments(text: str, context: int) -> Iterator[str]:
    """Keep short LLM prompts intact and reserve room for translated output.

    A UTF-8 byte budget also bounds byte-fallback tokens for uncommon scripts.
    Prefer whole sentences, then clauses and words on oversized sentences.
    """
    budget = max(64, (context - 256) // 2)
    if len(text.encode("utf-8")) <= budget:
        yield text
        return
    pending = ""
    for line in _LINE_BREAK.split(text):
        for sentence in _sentences(line):
            for part in _bounded(sentence, budget):
                if pending and len((pending + part).encode("utf-8")) > budget:
                    yield from _separate_spaces(pending)
                    pending = ""
                pending += part
    yield from _separate_spaces(pending)
