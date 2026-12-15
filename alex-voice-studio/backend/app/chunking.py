"""Sentence-aware text chunking for long-form narration.

Guarantees:
* No text is ever dropped: ``verify_chunks`` checks that the words of all
  chunks, in order, equal the words of the source script. The job submission
  path refuses to queue a job when this check fails.
* Chunks end on sentence boundaries whenever a sentence fits in the limit.
  Sentences longer than the limit are split on clause punctuation, and only
  as a last resort between words. Words are never cut.
* Each chunk carries the pause that should follow it, so that paragraph
  breaks sound like paragraph breaks after merging.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Abbreviations that end with a period but do not end a sentence.
_ABBREVIATIONS = {
    "mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "mt", "vs", "etc", "e.g", "i.e",
    "inc", "ltd", "co", "corp", "no", "vol", "fig", "approx", "dept", "est", "gen",
    "gov", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct",
    "nov", "dec", "u.s", "u.k", "u.n", "a.m", "p.m", "ph.d", "col", "lt", "sgt", "capt",
}

PAUSE_SENTENCE_MS = 280
PAUSE_PARAGRAPH_MS = 650
PAUSE_CLAUSE_MS = 120
PAUSE_WORD_MS = 40

_SENTENCE_END = re.compile(r"([.!?…]+[\"'”’)\]]*)(\s+)")
_CLAUSE_SPLIT = re.compile(r"(?<=[,;:—–])\s+|\s+(?=[—–]\s)")


@dataclass
class Chunk:
    index: int
    text: str
    pause_after_ms: int
    paragraph: int
    char_count: int = field(init=False)
    word_count: int = field(init=False)

    def __post_init__(self) -> None:
        self.char_count = len(self.text)
        self.word_count = len(self.text.split())


def normalize_text(text: str) -> str:
    """Normalise line endings and odd whitespace without removing content."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace(" ", " ").replace("​", "").replace("﻿", "")
    text = re.sub(r"[ \t\f\v]+", " ", text)
    return text.strip()


def split_paragraphs(text: str) -> list[str]:
    paragraphs = re.split(r"\n\s*\n", normalize_text(text))
    out = []
    for p in paragraphs:
        p = re.sub(r"\s*\n\s*", " ", p).strip()
        if p:
            out.append(p)
    return out


def _is_abbreviation(before: str) -> bool:
    token = before.rsplit(" ", 1)[-1].lower().rstrip(".")
    token = token.lstrip("(\"'“‘[")
    if token in _ABBREVIATIONS:
        return True
    # Single capital initial such as "J." in "J. R. R. Tolkien".
    return len(token) == 1 and token.isalpha()


def split_sentences(paragraph: str) -> list[str]:
    sentences: list[str] = []
    start = 0
    for m in _SENTENCE_END.finditer(paragraph):
        end = m.end(1)
        candidate = paragraph[start:end]
        punct = m.group(1)
        if punct.startswith(".") and len(punct.rstrip("\"'”’)]")) == 1 and _is_abbreviation(candidate[:-1]):
            continue
        # Do not split decimals like 3.14 (regex already requires whitespace after).
        nxt = paragraph[m.end():m.end() + 1]
        if punct == "." and nxt and nxt.islower():
            # "e.g. this" — lowercase continuation is almost never a new sentence.
            continue
        sentences.append(candidate.strip())
        start = m.end()
    tail = paragraph[start:].strip()
    if tail:
        sentences.append(tail)
    return [s for s in sentences if s]


def _split_long(sentence: str, max_chars: int) -> list[tuple[str, int]]:
    """Split a sentence that exceeds max_chars. Returns (piece, pause_ms)."""
    if len(sentence) <= max_chars:
        return [(sentence, PAUSE_SENTENCE_MS)]

    clauses = [c for c in _CLAUSE_SPLIT.split(sentence) if c and c.strip()]
    pieces: list[tuple[str, int]] = []
    current = ""
    for clause in clauses:
        clause = clause.strip()
        if len(clause) > max_chars:
            if current:
                pieces.append((current, PAUSE_CLAUSE_MS))
                current = ""
            words = clause.split(" ")
            buf = ""
            for w in words:
                if buf and len(buf) + 1 + len(w) > max_chars:
                    pieces.append((buf, PAUSE_WORD_MS))
                    buf = w
                else:
                    buf = f"{buf} {w}" if buf else w
            if buf:
                current = buf
            continue
        if current and len(current) + 1 + len(clause) > max_chars:
            pieces.append((current, PAUSE_CLAUSE_MS))
            current = clause
        else:
            current = f"{current} {clause}" if current else clause
    if current:
        pieces.append((current, PAUSE_SENTENCE_MS))
    return pieces


def chunk_text(text: str, max_chars: int = 400, min_chars: int = 1) -> list[Chunk]:
    """Split a script into narration chunks of at most ``max_chars`` characters.

    A single word longer than ``max_chars`` (e.g. a URL) is kept whole rather
    than cut, so such a chunk may exceed the limit.
    """
    if max_chars < 20:
        raise ValueError("max_chars must be at least 20")
    chunks: list[Chunk] = []
    for p_idx, paragraph in enumerate(split_paragraphs(text)):
        pieces: list[tuple[str, int]] = []
        for sentence in split_sentences(paragraph):
            pieces.extend(_split_long(sentence, max_chars))

        current = ""
        current_pause = PAUSE_SENTENCE_MS
        for piece, pause in pieces:
            if current and len(current) + 1 + len(piece) > max_chars:
                chunks.append(Chunk(len(chunks), current, current_pause, p_idx))
                current = piece
            else:
                current = f"{current} {piece}" if current else piece
            current_pause = pause
        if current:
            chunks.append(Chunk(len(chunks), current, PAUSE_PARAGRAPH_MS, p_idx))

    # Merge tiny trailing fragments into their predecessor when it fits, which
    # avoids generating one-word segments with odd prosody.
    merged: list[Chunk] = []
    for c in chunks:
        if (
            merged
            and c.char_count < min_chars
            and merged[-1].paragraph == c.paragraph
            and merged[-1].char_count + 1 + c.char_count <= max_chars
        ):
            prev = merged[-1]
            merged[-1] = Chunk(prev.index, f"{prev.text} {c.text}", c.pause_after_ms, prev.paragraph)
        else:
            merged.append(c)
    for i, c in enumerate(merged):
        c.index = i
    if merged:
        merged[-1].pause_after_ms = 0
    return merged


def _words(text: str) -> list[str]:
    return normalize_text(text).split()


def verify_chunks(source: str, chunks: list[Chunk]) -> None:
    """Raise ValueError if chunking lost, duplicated or reordered any word."""
    expected = _words(source)
    actual = [w for c in chunks for w in _words(c.text)]
    if expected != actual:
        for i, (a, b) in enumerate(zip(expected, actual)):
            if a != b:
                raise ValueError(f"Chunking mismatch at word {i}: expected {a!r}, got {b!r}")
        raise ValueError(
            f"Chunking word count mismatch: source has {len(expected)} words, chunks have {len(actual)}"
        )


def estimate_seconds(text: str, wpm: int = 150) -> float:
    words = len(text.split())
    return words / wpm * 60.0
