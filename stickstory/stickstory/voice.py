"""AI voice: one audio file per shot, so every picture is cut exactly on the words."""
from __future__ import annotations

import asyncio
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from .config import Settings


class VoiceError(RuntimeError):
    pass


def ffprobe_duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def _edge(text: str, out: Path, cfg: dict) -> None:
    try:
        import edge_tts
    except ImportError as e:
        raise VoiceError("pip install edge-tts") from e

    async def run():
        await edge_tts.Communicate(text, cfg.get("voice") or "vi-VN-NamMinhNeural",
                                   rate=cfg.get("rate", "+0%"),
                                   pitch=cfg.get("pitch", "+0Hz")).save(str(out))
    asyncio.run(run())


def _elevenlabs(text: str, out: Path, cfg: dict) -> None:
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        raise VoiceError("ELEVENLABS_API_KEY is not set (.env).")
    voice_id = cfg.get("voice")
    if not voice_id or voice_id.startswith("vi-VN"):
        raise VoiceError("Set [voice] voice = '<ElevenLabs voice_id>' in config.toml.")
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128",
        headers={"xi-api-key": key},
        json={"text": text, "model_id": cfg.get("model") or "eleven_multilingual_v2",
              "voice_settings": {"stability": 0.45, "similarity_boost": 0.8}},
        timeout=180)
    if r.status_code != 200:
        raise VoiceError(f"ElevenLabs {r.status_code}: {r.text[:300]}")
    out.write_bytes(r.content)


def _openai(text: str, out: Path, cfg: dict) -> None:
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise VoiceError("OPENAI_API_KEY is not set (.env).")
    voice = cfg.get("voice") or "alloy"
    if voice.startswith("vi-VN"):
        voice = "alloy"
    r = requests.post("https://api.openai.com/v1/audio/speech",
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": cfg.get("model") or "gpt-4o-mini-tts", "voice": voice,
                            "input": text, "response_format": "mp3",
                            "instructions": "Warm, curious YouTube explainer narrator. Natural pace."},
                      timeout=180)
    if r.status_code != 200:
        raise VoiceError(f"OpenAI TTS {r.status_code}: {r.text[:300]}")
    out.write_bytes(r.content)


def _silent(text: str, out: Path, cfg: dict) -> None:
    """Offline stand-in: silence as long as the text would take to read (~2.6 words/s)."""
    secs = max(1.0, len(text.split()) / 2.6)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "anullsrc=r=48000:cl=mono", "-t", f"{secs:.2f}", str(out)], check=True)


PROVIDERS = {"edge": _edge, "elevenlabs": _elevenlabs, "openai": _openai, "silent": _silent}


def _clean(raw: Path, wav: Path) -> None:
    """To 48 kHz mono WAV, trimming the silence TTS engines put at both ends."""
    trim = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,"
            "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,"
            "areverse")
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-i", str(raw), "-ac", "1", "-ar", "48000"]
    if "silent" not in raw.name:
        cmd += ["-af", trim]
    subprocess.run(cmd + [str(wav)], check=True)


def generate_voice(storyboard: dict, settings: Settings, out_dir: Path, log=print,
                   force: bool = False) -> None:
    """Writes voice/shot_###.wav and stores each shot's speech length in shot['voice_sec']."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = settings["voice"]
    fn = PROVIDERS.get(cfg["provider"])
    if not fn:
        raise VoiceError(f"Unknown voice provider '{cfg['provider']}'. Use: {', '.join(PROVIDERS)}")

    def one(shot):
        wav = out_dir / f"shot_{shot['id']:03d}.wav"
        if force or not wav.exists():
            ext = "wav" if cfg["provider"] == "silent" else "mp3"
            raw = out_dir / f"shot_{shot['id']:03d}.{cfg['provider']}.{ext}"
            for attempt in range(3):
                try:
                    fn(shot["narration"], raw, cfg)
                    break
                except Exception as e:  # network hiccups are common with TTS
                    log(f"voice shot {shot['id']} attempt {attempt + 1} failed: {e}")
                    if attempt == 2:
                        raise
            _clean(raw, wav)
            raw.unlink(missing_ok=True)
            log(f"voice {wav.name} ok")
        shot["voice_sec"] = round(ffprobe_duration(wav), 3)

    workers = 4 if cfg["provider"] in ("edge", "silent") else 2
    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(one, storyboard["shots"]))
