"""SRT subtitle generation.

Two methods:

* ``alignment`` (default, fast, no extra model): every merged segment's exact
  start/end time is known from the checkpoints, and its text is the exact
  script. Long segments are split into readable cues at punctuation, with
  time distributed proportionally to character count inside the segment.
* ``transcription``: Whisper word timestamps on the final audio, grouped into
  cues. Most precise per-word timing; costs one extra model load.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MAX_CUE_CHARS = 84      # two lines of ~42 characters
MAX_CUE_SECONDS = 6.0
LINE_CHARS = 42


@dataclass
class Cue:
    start: float
    end: float
    text: str


def format_timestamp(seconds: float) -> str:
    seconds = max(0.0, seconds)
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def wrap_lines(text: str, width: int = LINE_CHARS) -> str:
    """Break a cue into at most two balanced lines."""
    if len(text) <= width:
        return text
    words = text.split()
    best, best_score = text, float("inf")
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        score = max(len(a), len(b))
        if score < best_score:
            best, best_score = f"{a}\n{b}", score
    return best


def render_srt(cues: list[Cue]) -> str:
    blocks = []
    for i, c in enumerate(cues, 1):
        blocks.append(f"{i}\n{format_timestamp(c.start)} --> {format_timestamp(c.end)}\n{wrap_lines(c.text)}\n")
    return "\n".join(blocks)


def _split_for_cues(text: str, max_chars: int) -> list[str]:
    parts = re.split(r"(?<=[.!?…;:,—])\s+", text.strip())
    cues: list[str] = []
    cur = ""
    for p in parts:
        if len(p) > max_chars:
            for w in p.split():
                if cur and len(cur) + 1 + len(w) > max_chars:
                    cues.append(cur)
                    cur = w
                else:
                    cur = f"{cur} {w}" if cur else w
            continue
        if cur and len(cur) + 1 + len(p) > max_chars:
            cues.append(cur)
            cur = p
        else:
            cur = f"{cur} {p}" if cur else p
    if cur:
        cues.append(cur)
    return cues


def cues_from_segments(segments: list[tuple[str, float, float]], speed: float = 1.0,
                       max_chars: int = MAX_CUE_CHARS) -> list[Cue]:
    """segments: (text, start_seconds, end_seconds) on the un-sped merged timeline."""
    cues: list[Cue] = []
    for text, start, end in segments:
        pieces = _split_for_cues(text, max_chars)
        total = sum(len(p) for p in pieces) or 1
        t = start
        for p in pieces:
            d = (end - start) * len(p) / total
            cues.append(Cue(t / speed, (t + d) / speed, p))
            t += d
    return cues


def cues_from_words(words: list[dict], max_chars: int = MAX_CUE_CHARS,
                    max_seconds: float = MAX_CUE_SECONDS) -> list[Cue]:
    cues: list[Cue] = []
    cur: list[dict] = []

    def flush() -> None:
        if cur:
            text = "".join(w["word"] for w in cur).strip()
            text = re.sub(r"\s+", " ", text)
            cues.append(Cue(cur[0]["start"], cur[-1]["end"], text))
            cur.clear()

    for w in words:
        if cur:
            text_len = len("".join(x["word"] for x in cur)) + len(w["word"])
            if text_len > max_chars or w["end"] - cur[0]["start"] > max_seconds:
                flush()
        cur.append(w)
        if re.search(r"[.!?…]$", w["word"].strip()) and w["end"] - cur[0]["start"] > 1.2:
            flush()
    flush()
    return cues
