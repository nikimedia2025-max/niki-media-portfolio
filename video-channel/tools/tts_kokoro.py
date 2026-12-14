#!/usr/bin/env python3
"""tts_kokoro.py — giọng đọc tiếng Anh miễn phí, chạy trên máy (Kokoro-82M, giấy phép Apache-2.0).
  python tools/tts_kokoro.py <file-chữ> <file-wav-ra> [giọng] [tốc-độ]
Mô hình: tools/kokoro/kokoro-v1.0.onnx + voices-v1.0.bin
(tải từ github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0)."""
import os, sys
from pathlib import Path
import soundfile as sf
from kokoro_onnx import Kokoro

D = Path(__file__).resolve().parent / "kokoro"
text = Path(sys.argv[1]).read_text(encoding="utf-8").strip()
voice = sys.argv[3] if len(sys.argv) > 3 else os.environ.get("NUB_VOICE", "am_michael")
speed = float(sys.argv[4]) if len(sys.argv) > 4 else float(os.environ.get("NUB_SPEED", "0.95"))
k = Kokoro(str(D / "kokoro-v1.0.onnx"), str(D / "voices-v1.0.bin"))
audio, sr = k.create(text, voice=voice, speed=speed, lang="en-us")
sf.write(sys.argv[2], audio, sr)
