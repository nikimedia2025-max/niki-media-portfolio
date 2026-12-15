"""Audio utilities built on FFmpeg + NumPy.

Segments are stored as 16-bit mono WAV checkpoints. Merging streams them to
disk one at a time so multi-hour narrations never sit in RAM at once.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

EXPORT_FORMATS = {"mp3", "wav", "flac"}


class AudioError(RuntimeError):
    pass


def ffmpeg_bin() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise AudioError("FFmpeg was not found. Install it with: brew install ffmpeg")
    return path


def ffprobe_bin() -> str:
    path = shutil.which("ffprobe")
    if not path:
        raise AudioError("ffprobe was not found. Install FFmpeg with: brew install ffmpeg")
    return path


def _run(args: list[str]) -> subprocess.CompletedProcess:
    proc = subprocess.run(args, capture_output=True, text=True)
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-12:])
        raise AudioError(f"{Path(args[0]).name} failed: {tail}")
    return proc


def probe_duration(path: Path) -> float:
    proc = _run([
        ffprobe_bin(), "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ])
    try:
        return float(proc.stdout.strip())
    except ValueError as exc:
        raise AudioError(f"Could not read duration of {path.name}") from exc


def convert_to_wav(src: Path, dst: Path, sample_rate: int = 24000, start: float = 0.0,
                   duration: float | None = None) -> Path:
    """Decode any FFmpeg-readable audio (MP3, WAV, M4A, ...) to mono 16-bit WAV."""
    args = [ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error"]
    if start > 0:
        args += ["-ss", f"{start:.3f}"]
    args += ["-i", str(src)]
    if duration is not None:
        args += ["-t", f"{duration:.3f}"]
    args += ["-ac", "1", "-ar", str(sample_rate), "-c:a", "pcm_s16le", str(dst)]
    dst.parent.mkdir(parents=True, exist_ok=True)
    _run(args)
    return dst


def write_wav(path: Path, samples: np.ndarray, sample_rate: int) -> None:
    samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.wav")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm.tobytes())
    tmp.replace(path)  # atomic: a checkpoint is either complete or absent


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2:
            raise AudioError(f"{path.name}: expected 16-bit PCM WAV")
        sr = w.getframerate()
        ch = w.getnchannels()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    return data, sr


def trim_silence(samples: np.ndarray, sample_rate: int, threshold_db: float = -45.0,
                 pad_ms: int = 60) -> np.ndarray:
    """Remove leading/trailing near-silence so inter-chunk pauses stay consistent."""
    if samples.size == 0:
        return samples
    frame = max(1, int(sample_rate * 0.01))
    n = samples.size // frame
    if n == 0:
        return samples
    frames = samples[: n * frame].reshape(n, frame)
    rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)
    loud = np.where(20 * np.log10(rms) > threshold_db)[0]
    if loud.size == 0:
        return samples
    pad = int(sample_rate * pad_ms / 1000)
    start = max(0, loud[0] * frame - pad)
    end = min(samples.size, (loud[-1] + 1) * frame + pad)
    return samples[start:end]


@dataclass
class ValidationResult:
    ok: bool
    reason: str
    duration: float
    expected: float
    rms_db: float
    peak: float


def validate_segment(samples: np.ndarray, sample_rate: int, text: str, wpm: int = 150) -> ValidationResult:
    """Reject audio that is empty, silent, corrupted or wildly the wrong length.

    The length bounds are deliberately loose: they catch runaway generation
    (the model babbling until max_tokens) and truncated output, not normal
    variation in pacing.
    """
    samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    duration = samples.size / float(sample_rate) if sample_rate else 0.0
    words = max(1, len(text.split()))
    expected = words / wpm * 60.0
    if samples.size == 0:
        return ValidationResult(False, "empty audio", 0.0, expected, -120.0, 0.0)
    if not np.all(np.isfinite(samples)):
        return ValidationResult(False, "audio contains NaN/Inf values", duration, expected, -120.0, 0.0)
    rms = float(np.sqrt(np.mean(samples ** 2)))
    rms_db = 20 * math.log10(rms + 1e-12)
    peak = float(np.max(np.abs(samples)))
    if rms_db < -55.0:
        return ValidationResult(False, f"audio is silent ({rms_db:.1f} dBFS)", duration, expected, rms_db, peak)
    min_dur = max(0.25, expected * 0.35 - 0.5)
    max_dur = expected * 2.6 + 3.0
    if duration < min_dur:
        return ValidationResult(False, f"too short: {duration:.1f}s for ~{expected:.1f}s of text", duration, expected, rms_db, peak)
    if duration > max_dur:
        return ValidationResult(False, f"too long: {duration:.1f}s for ~{expected:.1f}s of text (runaway generation)", duration, expected, rms_db, peak)
    clipped = float(np.mean(np.abs(samples) >= 0.999))
    if clipped > 0.01:
        return ValidationResult(False, f"heavy clipping ({clipped:.1%} of samples)", duration, expected, rms_db, peak)
    return ValidationResult(True, "ok", duration, expected, rms_db, peak)


def merge_segments(segment_paths: list[Path], pauses_ms: list[int], dst: Path, sample_rate: int,
                   fade_ms: int = 8) -> float:
    """Concatenate WAV checkpoints with silence gaps, streaming to disk.

    Short fades at every boundary prevent clicks. Returns duration in seconds.
    """
    if len(segment_paths) != len(pauses_ms):
        raise ValueError("segment_paths and pauses_ms must be the same length")
    dst.parent.mkdir(parents=True, exist_ok=True)
    fade = int(sample_rate * fade_ms / 1000)
    total = 0
    with wave.open(str(dst), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(sample_rate)
        for path, pause in zip(segment_paths, pauses_ms):
            data, sr = read_wav(path)
            if sr != sample_rate:
                raise AudioError(f"{path.name} has sample rate {sr}, expected {sample_rate}")
            if fade and data.size > 2 * fade:
                ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
                data = data.copy()
                data[:fade] *= ramp
                data[-fade:] *= ramp[::-1]
            gap = np.zeros(int(sample_rate * pause / 1000), dtype=np.float32)
            chunk = np.concatenate([data, gap])
            out.writeframes((np.clip(chunk, -1, 1) * 32767).astype("<i2").tobytes())
            total += chunk.size
    return total / sample_rate


def atempo_chain(speed: float) -> list[str]:
    """FFmpeg atempo accepts 0.5–2.0 per instance; chain for other values."""
    if speed <= 0:
        raise ValueError("speed must be positive")
    filters = []
    s = speed
    while s > 2.0:
        filters.append("atempo=2.0")
        s /= 2.0
    while s < 0.5:
        filters.append("atempo=0.5")
        s /= 0.5
    if abs(s - 1.0) > 1e-3:
        filters.append(f"atempo={s:.4f}")
    return filters


def _loudnorm_measure(src: Path, pre_filters: list[str], target: float, tp: float, lra: float) -> dict:
    af = ",".join(pre_filters + [f"loudnorm=I={target}:TP={tp}:LRA={lra}:print_format=json"])
    proc = _run([ffmpeg_bin(), "-hide_banner", "-nostats", "-i", str(src), "-af", af, "-f", "null", "-"])
    match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr, re.S)
    if not match:
        raise AudioError("Could not parse loudnorm measurement")
    return json.loads(match.group(0))


@dataclass
class ExportResult:
    path: Path
    duration: float
    size_bytes: int
    loudness_lufs: float | None


def export_audio(src_wav: Path, dst: Path, fmt: str, *, speed: float = 1.0, normalize: bool = True,
                 target_lufs: float = -16.0, true_peak: float = -1.5, lra: float = 11.0,
                 mp3_bitrate: str = "192k") -> ExportResult:
    """Apply speed change and two-pass EBU R128 loudness normalisation, then encode."""
    fmt = fmt.lower()
    if fmt not in EXPORT_FORMATS:
        raise ValueError(f"Unsupported format {fmt!r}; choose one of {sorted(EXPORT_FORMATS)}")
    filters = atempo_chain(speed)
    loudness: float | None = None
    if normalize:
        m = _loudnorm_measure(src_wav, filters, target_lufs, true_peak, lra)
        filters = filters + [
            f"loudnorm=I={target_lufs}:TP={true_peak}:LRA={lra}"
            f":measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
            f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true"
        ]
    args = [ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(src_wav)]
    if filters:
        args += ["-af", ",".join(filters)]
    if fmt == "mp3":
        args += ["-ar", "44100", "-ac", "1", "-c:a", "libmp3lame", "-b:a", mp3_bitrate]
    elif fmt == "wav":
        args += ["-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le"]
    else:
        args += ["-ar", "24000", "-ac", "1", "-c:a", "flac"]
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.stem + ".partial" + dst.suffix)
    _run(args + [str(tmp)])
    tmp.replace(dst)
    if normalize:
        loudness = measure_loudness(dst)
    return ExportResult(dst, probe_duration(dst), dst.stat().st_size, loudness)


def measure_loudness(path: Path) -> float | None:
    proc = subprocess.run(
        [ffmpeg_bin(), "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    matches = re.findall(r"I:\s+(-?[\d.]+) LUFS", proc.stderr)
    return float(matches[-1]) if matches else None


def compute_peaks(wav_path: Path, buckets: int = 600) -> list[float]:
    """Downsampled absolute peaks (0..1) for drawing a waveform."""
    peaks = np.zeros(buckets, dtype=np.float32)
    with wave.open(str(wav_path), "rb") as w:
        total = w.getnframes()
        if total == 0:
            return peaks.tolist()
        per = max(1, math.ceil(total / buckets))
        for b in range(buckets):
            frames = w.readframes(per)
            if not frames:
                break
            arr = np.frombuffer(frames, dtype="<i2")
            peaks[b] = np.max(np.abs(arr)) / 32768.0 if arr.size else 0.0
    return [round(float(p), 4) for p in peaks]
