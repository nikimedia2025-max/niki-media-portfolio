"""Persistent, sequential generation worker.

One background thread processes the SQLite job queue in order. Each chunk is
generated, validated, and written to disk as a WAV checkpoint before the next
starts, so a crash, quit, pause or failure never loses completed audio.
Sequential generation keeps peak unified-memory use flat on a 16 GB M1.
"""

from __future__ import annotations

import logging
import math
import re
import shutil
import threading
import time
from pathlib import Path
from typing import Any

from . import audio, memory, srt
from .config import (
    CODEC_TOKENS_PER_SECOND,
    MAX_SEGMENT_ATTEMPTS,
    NARRATION_WPM,
    SAMPLE_RATE,
    STT_MODELS,
    Settings,
)
from .db import Database
from .engine import BaseEngine, SynthesisParams

log = logging.getLogger("alex.worker")

DEFAULT_JOB_SETTINGS: dict[str, Any] = {
    "chunk_chars": 400,
    "speed": 1.0,
    "format": "mp3",
    "normalize": True,
    "target_lufs": -16.0,
    "srt": "alignment",          # none | alignment | transcription
    "language": "english",
    "temperature": 0.7,
    "top_k": 50,
    "top_p": 1.0,
    "repetition_penalty": 1.05,
    "seed": 1234,
    "trim_silence": True,
    "keep_segments": True,
    "preview": False,
}


def merge_settings(user: dict[str, Any] | None) -> dict[str, Any]:
    s = dict(DEFAULT_JOB_SETTINGS)
    for k, v in (user or {}).items():
        if k in s and v is not None:
            s[k] = v
    s["speed"] = float(min(2.0, max(0.5, float(s["speed"]))))
    s["format"] = str(s["format"]).lower()
    if s["format"] not in audio.EXPORT_FORMATS:
        raise ValueError(f"format must be one of {sorted(audio.EXPORT_FORMATS)}")
    if s["srt"] not in ("none", "alignment", "transcription"):
        raise ValueError("srt must be none, alignment or transcription")
    s["chunk_chars"] = int(s["chunk_chars"])
    return s


def max_tokens_for(text: str) -> int:
    """Generous ceiling (~3x expected length) that still stops runaway output."""
    expected = len(text.split()) / NARRATION_WPM * 60.0
    return int(min(4096, max(160, math.ceil((expected * 3 + 6) * CODEC_TOKENS_PER_SECOND))))


def safe_filename(title: str) -> str:
    name = re.sub(r"[^\w\- ]+", "", title).strip().replace(" ", "_")
    return (name or "narration")[:60]


class JobControl(Exception):
    def __init__(self, action: str):
        super().__init__(action)
        self.action = action


class Worker:
    def __init__(self, db: Database, engine: BaseEngine, settings: Settings,
                 idle_unload_seconds: float = 300.0, poll_seconds: float = 0.5):
        self.db = db
        self.engine = engine
        self.settings = settings
        self.idle_unload_seconds = idle_unload_seconds
        self.poll_seconds = poll_seconds
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._requests: dict[str, str] = {}   # job_id -> "pause" | "cancel"
        self._req_lock = threading.Lock()
        self.current_job_id: str | None = None
        self.current_stage: str = "idle"
        self.version = 0                      # bumped on every state change (for SSE)
        self._last_activity = time.time()
        self.seg_timings: list[float] = []

    # ---- lifecycle --------------------------------------------------------
    def start(self) -> None:
        recovered = self.db.recover_interrupted()
        if recovered:
            log.info("Re-queued %d interrupted job(s)", recovered)
        self._thread = threading.Thread(target=self._loop, name="alex-worker", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 10.0) -> None:
        self._stop.set()
        self._wake.set()
        if self.current_job_id:
            self.request(self.current_job_id, "pause")
        if self._thread:
            self._thread.join(timeout)

    def notify(self) -> None:
        self.version += 1
        self._wake.set()

    # ---- control ----------------------------------------------------------
    def request(self, job_id: str, action: str) -> None:
        with self._req_lock:
            self._requests[job_id] = action
        self.notify()

    def _check_control(self, job_id: str) -> None:
        with self._req_lock:
            action = self._requests.pop(job_id, None)
        if action:
            raise JobControl(action)

    # ---- main loop ----------------------------------------------------------
    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                job = self.db.next_queued_job()
            except Exception:  # pragma: no cover - db closed during shutdown
                log.exception("Queue read failed")
                job = None
            if job is None:
                self._maybe_idle_unload()
                self._wake.wait(self.poll_seconds)
                self._wake.clear()
                continue
            self.run_job(job)
            self._last_activity = time.time()

    def _maybe_idle_unload(self) -> None:
        if (self.engine.loaded_id and self.idle_unload_seconds >= 0
                and time.time() - self._last_activity > self.idle_unload_seconds):
            log.info("Idle for %.0fs: unloading %s to free memory", self.idle_unload_seconds, self.engine.loaded_id)
            self.engine.unload()
            self.notify()

    def _set(self, job_id: str, **fields: Any) -> None:
        self.db.update_job(job_id, **fields)
        self.notify()

    def _wait_for_memory(self, job_id: str) -> None:
        for attempt in range(6):
            snap = memory.snapshot()
            if snap["pressure"] != "critical":
                return
            memory.release_memory()
            self._set(job_id, message=f"Memory pressure critical — waiting ({attempt + 1}/6)")
            time.sleep(5)
            self._check_control(job_id)
        raise JobControl("memory")

    # ---- job execution ------------------------------------------------------
    def run_job(self, job: dict[str, Any]) -> None:
        job_id = job["id"]
        if not self.db.claim_job(job_id):
            return  # paused/cancelled between dequeue and start
        self.current_job_id = job_id
        self.seg_timings = []
        job_dir = self.settings.jobs_dir / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        self.notify()
        try:
            self._generate_segments(job, job_dir)
            self._finalize(job, job_dir)
        except JobControl as ctl:
            if ctl.action == "cancel":
                self._set(job_id, status="cancelled", message="Cancelled", finished_at=time.time())
            elif ctl.action == "memory":
                self._set(job_id, status="paused",
                          message="Paused: memory pressure stayed critical. Close other apps, then Resume.")
            else:
                self._set(job_id, status="paused", message="Paused — completed segments are saved")
        except Exception as exc:  # noqa: BLE001
            log.exception("Job %s failed", job_id)
            self._set(job_id, status="failed", error=str(exc)[:2000], message="Failed — click Retry to resume",
                      finished_at=time.time())
        finally:
            self.current_job_id = None
            self.current_stage = "idle"
            with self._req_lock:
                self._requests.pop(job_id, None)
            memory.release_memory()
            self.notify()

    def _generate_segments(self, job: dict[str, Any], job_dir: Path) -> None:
        job_id = job["id"]
        s = job["settings"]
        voice = self.db.get_voice(job["voice_id"])
        if voice is None:
            raise RuntimeError("The voice for this job was deleted")
        ref_path = Path(voice["ref_audio"])
        if not ref_path.exists():
            raise RuntimeError(f"Reference audio missing: {ref_path}")

        pending = [seg for seg in self.db.segments(job_id) if seg["status"] != "done"]
        # A 'done' checkpoint whose file vanished must be regenerated.
        for seg in self.db.segments(job_id):
            if seg["status"] == "done" and not (seg["path"] and Path(seg["path"]).exists()):
                self.db.update_segment(job_id, seg["idx"], status="pending")
                pending.append(seg)
        pending.sort(key=lambda x: x["idx"])
        if not pending:
            return

        self.current_stage = "loading model"
        self._set(job_id, message=f"Loading {job['model_id']}")
        self.engine.ensure_loaded(job["model_id"])
        ref = self.engine.prepare_reference(ref_path)

        total = job["total_segments"]
        for seg in pending:
            self._check_control(job_id)
            self._wait_for_memory(job_id)
            idx = seg["idx"]
            self.current_stage = f"segment {idx + 1}/{total}"
            self._set(job_id, message=f"Generating segment {idx + 1} of {total}")
            last_error = "unknown error"
            attempts = int(seg["attempts"] or 0)
            for attempt in range(MAX_SEGMENT_ATTEMPTS):
                # Attempt 0 uses the job seed for every chunk so that sampling
                # behaviour is identical across the narration; retries perturb it.
                seed = int(s["seed"]) + attempt * 7919
                params = SynthesisParams(
                    language=s["language"], temperature=float(s["temperature"]), top_k=int(s["top_k"]),
                    top_p=float(s["top_p"]), repetition_penalty=float(s["repetition_penalty"]),
                    max_tokens=max_tokens_for(seg["text"]), seed=seed,
                )
                t0 = time.time()
                attempts += 1
                try:
                    samples, sr = self.engine.synthesize(job["model_id"], seg["text"], ref, voice["ref_text"], params)
                except Exception as exc:  # noqa: BLE001
                    last_error = f"generation error: {exc}"
                    log.warning("Job %s seg %d attempt %d: %s", job_id, idx, attempt + 1, last_error)
                    memory.release_memory()
                    continue
                if sr != SAMPLE_RATE:
                    last_error = f"unexpected sample rate {sr}"
                    continue
                if s.get("trim_silence", True):
                    samples = audio.trim_silence(samples, sr)
                check = audio.validate_segment(samples, sr, seg["text"], NARRATION_WPM)
                if not check.ok:
                    last_error = f"validation failed: {check.reason}"
                    log.warning("Job %s seg %d attempt %d: %s", job_id, idx, attempt + 1, last_error)
                    continue
                path = job_dir / f"seg_{idx:05d}.wav"
                audio.write_wav(path, samples, sr)
                gen_s = time.time() - t0
                self.seg_timings.append(gen_s)
                self.db.update_segment(job_id, idx, status="done", path=str(path), duration=check.duration,
                                       attempts=attempts, seed=seed, error=None, gen_seconds=gen_s)
                self._set(job_id, done_segments=self.db.count_done(job_id))
                break
            else:
                self.db.update_segment(job_id, idx, status="failed", attempts=attempts, error=last_error)
                raise RuntimeError(f"Segment {idx + 1} failed after {MAX_SEGMENT_ATTEMPTS} attempts: {last_error}")

    def _finalize(self, job: dict[str, Any], job_dir: Path) -> None:
        job_id = job["id"]
        s = job["settings"]
        segs = self.db.segments(job_id)
        missing = [x["idx"] + 1 for x in segs if x["status"] != "done" or not x["path"] or not Path(x["path"]).exists()]
        if missing:
            raise RuntimeError(f"Cannot merge: segments not complete: {missing[:10]}")

        self.current_stage = "merging"
        self._set(job_id, message="Validating and merging audio")
        # Re-validate every checkpoint from disk before merging.
        for x in segs:
            data, sr = audio.read_wav(Path(x["path"]))
            check = audio.validate_segment(data, sr, x["text"], NARRATION_WPM)
            if not check.ok:
                self.db.update_segment(job_id, x["idx"], status="pending")
                raise RuntimeError(f"Checkpoint for segment {x['idx'] + 1} is invalid ({check.reason}); click Retry")

        merged = job_dir / "merged.wav"
        paths = [Path(x["path"]) for x in segs]
        pauses = [int(x["pause_after_ms"]) for x in segs]
        audio.merge_segments(paths, pauses, merged, SAMPLE_RATE)

        self._check_control(job_id)
        self.current_stage = "exporting"
        self._set(job_id, message=f"Normalising loudness and exporting {s['format'].upper()}")
        stamp = time.strftime("%Y%m%d-%H%M%S")
        base = f"{safe_filename(job['title'])}_{stamp}"
        out_dir = self.settings.outputs_dir
        dst = out_dir / f"{base}.{s['format']}"
        result = audio.export_audio(merged, dst, s["format"], speed=float(s["speed"]),
                                    normalize=bool(s["normalize"]), target_lufs=float(s["target_lufs"]))

        srt_path = None
        if s["srt"] != "none":
            self.current_stage = "subtitles"
            self._set(job_id, message="Generating SRT subtitles")
            srt_path = out_dir / f"{base}.srt"
            srt_path.write_text(self._build_srt(job, segs, merged, float(s["speed"])), encoding="utf-8")

        # Waveform peaks from a WAV rendering of the final output.
        peaks_src = merged
        if abs(float(s["speed"]) - 1.0) > 1e-3:
            peaks_src = job_dir / "final_preview.wav"
            audio.convert_to_wav(dst, peaks_src, SAMPLE_RATE)
        peaks = audio.compute_peaks(peaks_src)

        voice = self.db.get_voice(job["voice_id"]) or {"name": "?"}
        out = self.db.add_output(
            job_id=job_id, title=job["title"], voice_name=voice["name"], model_id=job["model_id"],
            format=s["format"], path=str(result.path), srt_path=str(srt_path) if srt_path else None,
            duration=result.duration, size_bytes=result.size_bytes, loudness_lufs=result.loudness_lufs,
            peaks=peaks,
        )
        if not s.get("keep_segments", True):
            shutil.rmtree(job_dir, ignore_errors=True)
        else:
            merged.unlink(missing_ok=True)
            (job_dir / "final_preview.wav").unlink(missing_ok=True)
        self._set(job_id, status="completed", output_id=out["id"], finished_at=time.time(),
                  message=f"Done — {result.duration:.1f}s of audio")

    def _build_srt(self, job: dict[str, Any], segs: list[dict[str, Any]], merged: Path, speed: float) -> str:
        if job["settings"]["srt"] == "transcription":
            stt_id = self.settings.stt_model if self.settings.stt_model in STT_MODELS else "whisper-small"
            # Only one model in memory: this unloads the TTS model first.
            transcript = self.engine.transcribe(stt_id, merged, language="en", word_timestamps=True)
            if transcript.words:
                cues = srt.cues_from_words(transcript.words)
                for c in cues:
                    c.start /= speed
                    c.end /= speed
                return srt.render_srt(cues)
            log.warning("Transcription returned no word timings; falling back to alignment")
        timeline = []
        t = 0.0
        for x in segs:
            dur = float(x["duration"])
            timeline.append((x["text"], t, t + dur))
            t += dur + int(x["pause_after_ms"]) / 1000.0
        return srt.render_srt(srt.cues_from_segments(timeline, speed=speed))

    # ---- status ---------------------------------------------------------------
    def eta_seconds(self, job: dict[str, Any]) -> float | None:
        if not self.seg_timings or job["status"] != "running":
            return None
        avg = sum(self.seg_timings[-8:]) / len(self.seg_timings[-8:])
        return avg * (job["total_segments"] - job["done_segments"])
