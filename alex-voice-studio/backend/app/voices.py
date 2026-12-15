"""Voice profile creation: reference audio preparation and transcription.

Qwen3-TTS Base clones a voice from (reference audio, exact transcript of that
audio). Accuracy of the transcript matters for quality, so:

* If the user supplies a transcript, the full reference audio is used as-is
  (it cannot be trimmed safely without word timings).
* Otherwise Whisper transcribes the clip with word timestamps, and long clips
  are trimmed at the last sentence end before ``max_ref_seconds`` so the audio
  and its transcript stay exactly matched. Shorter references also make every
  chunk faster to generate.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

from . import audio
from .config import SAMPLE_RATE, Settings
from .db import Database, new_id
from .engine import BaseEngine

AUDIO_TYPES = {".mp3", ".wav", ".m4a", ".flac", ".aac", ".ogg"}
DEFAULT_MAX_REF_SECONDS = 15.0
MIN_REF_SECONDS = 3.0


def choose_reference_window(words: list[dict[str, Any]], max_seconds: float) -> tuple[float, str]:
    """Return (end_time, transcript) for the best cut at or before max_seconds."""
    if not words:
        return 0.0, ""
    if words[-1]["end"] <= max_seconds:
        return words[-1]["end"], _join(words)
    best_sentence = None
    best_word = None
    for i, w in enumerate(words):
        if w["end"] > max_seconds:
            break
        best_word = i
        if re.search(r"[.!?…][\"'”’)]*$", w["word"].strip()) and w["end"] >= MIN_REF_SECONDS:
            best_sentence = i
    cut = best_sentence if best_sentence is not None else best_word
    if cut is None:
        cut = 0
    return words[cut]["end"], _join(words[: cut + 1])


def _join(words: list[dict[str, Any]]) -> str:
    return re.sub(r"\s+", " ", "".join(w["word"] for w in words)).strip()


def create_voice(
    *,
    db: Database,
    engine: BaseEngine,
    settings: Settings,
    source_file: Path,
    name: str,
    language: str = "english",
    style: str = "",
    description: str = "",
    ref_text: str | None = None,
    max_ref_seconds: float = DEFAULT_MAX_REF_SECONDS,
    is_default: bool = False,
    consent: bool = False,
    stt_model: str | None = None,
    voice_id: str | None = None,
) -> dict[str, Any]:
    if not consent:
        raise ValueError("Please confirm you own or are authorised to clone this voice.")
    if source_file.suffix.lower() not in AUDIO_TYPES:
        raise ValueError(f"Unsupported audio type {source_file.suffix}; use MP3 or WAV")
    voice_id = voice_id or new_id()
    vdir = settings.voices_dir / voice_id
    vdir.mkdir(parents=True, exist_ok=True)
    stored_source = vdir / f"source{source_file.suffix.lower()}"
    if source_file.resolve() != stored_source.resolve():
        shutil.copyfile(source_file, stored_source)

    full_wav = audio.convert_to_wav(stored_source, vdir / "full.wav", SAMPLE_RATE)
    full_dur = audio.probe_duration(full_wav)
    if full_dur < MIN_REF_SECONDS:
        shutil.rmtree(vdir, ignore_errors=True)
        raise ValueError(f"Reference audio is only {full_dur:.1f}s; provide at least {MIN_REF_SECONDS:.0f}s")

    ref_path = vdir / "reference.wav"
    if ref_text and ref_text.strip():
        shutil.copyfile(full_wav, ref_path)
        final_text, ref_seconds = ref_text.strip(), full_dur
    else:
        transcript = engine.transcribe(stt_model or settings.stt_model, full_wav, language=_whisper_lang(language))
        end, final_text = choose_reference_window(transcript.words, max_ref_seconds)
        if not final_text:
            final_text = transcript.text
            end = full_dur
        # Small tail so the last phoneme is not clipped.
        end = min(full_dur, end + 0.15)
        audio.convert_to_wav(full_wav, ref_path, SAMPLE_RATE, duration=end)
        ref_seconds = end
        (vdir / "transcript.json").write_text(json.dumps(
            {"text": transcript.text, "words": transcript.words}, indent=1))

    return db.add_voice(
        id=voice_id, name=name.strip() or "Untitled voice", language=language, style=style,
        description=description, source_audio=str(stored_source), ref_audio=str(ref_path),
        ref_text=final_text, ref_seconds=round(ref_seconds, 2), is_default=int(is_default),
        consent=int(consent),
    )


def _whisper_lang(language: str) -> str | None:
    mapping = {"english": "en", "chinese": "zh", "japanese": "ja", "korean": "ko", "german": "de",
               "french": "fr", "russian": "ru", "portuguese": "pt", "spanish": "es", "italian": "it"}
    return mapping.get(language.lower())


def ensure_default_voice(db: Database, engine: BaseEngine, settings: Settings) -> None:
    """Install the bundled 'Alex' documentary narrator on first launch."""
    if db.list_voices():
        return
    src = settings.assets_dir / "voices" / "Alex.mp3"
    meta_path = settings.assets_dir / "voices" / "Alex.json"
    if not src.exists():
        return
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    vid = "alex"
    vdir = settings.voices_dir / vid
    vdir.mkdir(parents=True, exist_ok=True)
    stored = vdir / "source.mp3"
    shutil.copyfile(src, stored)
    if meta.get("ref_text") and meta.get("ref_end"):
        # Pre-computed, verified transcript of the first sentences of Alex.mp3.
        audio.convert_to_wav(stored, vdir / "full.wav", SAMPLE_RATE)
        ref_path = audio.convert_to_wav(stored, vdir / "reference.wav", SAMPLE_RATE, duration=float(meta["ref_end"]))
        db.add_voice(
            id=vid, name="Alex", language="english", style="Documentary narration",
            description="American English narrator. Calm, cinematic documentary delivery.",
            source_audio=str(stored), ref_audio=str(ref_path), ref_text=meta["ref_text"],
            ref_seconds=float(meta["ref_end"]), is_default=1, consent=1,
        )
    else:
        create_voice(
            db=db, engine=engine, settings=settings, source_file=stored, name="Alex",
            language="english", style="Documentary narration",
            description="American English narrator. Calm, cinematic documentary delivery.",
            is_default=True, consent=True, voice_id=vid,
        )
