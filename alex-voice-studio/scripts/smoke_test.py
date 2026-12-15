"""Verify model initialisation and run a real generation on Apple Silicon.

1. Installs the default 'Alex' voice (Whisper transcribes Alex.mp3 and trims
   the reference to whole sentences).
2. Loads the chosen Qwen3-TTS model with MLX and clones Alex on a test line.
3. Validates the audio and writes data/smoke_test.wav.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import audio, memory  # noqa: E402
from app.config import load_settings  # noqa: E402
from app.db import Database  # noqa: E402
from app.engine import SynthesisParams, create_engine  # noqa: E402
from app.voices import ensure_default_voice  # noqa: E402

LINE = "What if the apocalypse happened tomorrow? This is Alex, narrating locally on your Mac."


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen3-1.7b")
    args = ap.parse_args()

    settings = load_settings()
    settings.ensure_dirs()
    engine = create_engine("mlx")
    db = Database(settings.db_path)

    print("==> Preparing default voice 'Alex' (Whisper transcription of the reference)…")
    ensure_default_voice(db, engine, settings)
    voice = db.get_voice("alex") or next((v for v in db.list_voices() if v["is_default"]), None)
    if voice is None:
        print("!! Default voice could not be created (assets/voices/Alex.mp3 missing?)")
        return 1
    print(f"    reference: {voice['ref_seconds']:.1f}s")
    print(f"    transcript: {voice['ref_text']}")
    print("    (If any word is wrong, fix it in the app: Voice library → Alex → Edit transcript.)")

    print(f"==> Loading {args.model} with MLX…")
    t0 = time.time()
    engine.ensure_loaded(args.model)
    print(f"    loaded in {time.time() - t0:.1f}s")

    print("==> Generating test sentence…")
    ref = engine.prepare_reference(Path(voice["ref_audio"]))
    t0 = time.time()
    samples, sr = engine.synthesize(args.model, LINE, ref, voice["ref_text"], SynthesisParams(seed=1234))
    gen = time.time() - t0
    samples = audio.trim_silence(samples, sr)
    check = audio.validate_segment(samples, sr, LINE)
    out = settings.data_dir / "smoke_test.wav"
    audio.write_wav(out, samples, sr)
    mem = memory.snapshot()
    print(f"    {check.duration:.1f}s audio in {gen:.1f}s (RTF {gen / max(check.duration, 0.01):.2f})")
    if mem.get("mlx"):
        print(f"    MLX peak memory: {mem['mlx']['peak_gb']:.2f} GB")
    print(f"    wrote {out}")
    engine.unload()
    db.close()
    if not check.ok:
        print(f"!! Audio validation failed: {check.reason}")
        return 1
    print("==> Smoke test passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
