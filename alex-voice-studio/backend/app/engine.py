"""Inference engines.

``MLXEngine`` runs Qwen3-TTS (Base) voice cloning and Whisper transcription
through mlx-audio on Apple Silicon (Metal). It keeps at most ONE model in
memory: loading a TTS model unloads Whisper and vice versa.

``FakeEngine`` produces deterministic synthetic audio and is used by the test
suite and for UI development on machines without Apple Silicon.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from .config import SAMPLE_RATE, STT_MODELS, TTS_MODELS, ModelSpec
from .memory import configure_mlx_limits, release_memory

log = logging.getLogger("alex.engine")


@dataclass
class SynthesisParams:
    language: str = "english"
    temperature: float = 0.7
    top_k: int = 50
    top_p: float = 1.0
    repetition_penalty: float = 1.05
    max_tokens: int | None = None
    seed: int = 1234


@dataclass
class Transcript:
    text: str
    language: str | None = None
    words: list[dict[str, Any]] = field(default_factory=list)  # {"word","start","end"}


class EngineError(RuntimeError):
    pass


class BaseEngine:
    name = "base"

    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.loaded_id: str | None = None
        self.load_seconds: float | None = None

    # -- model management --------------------------------------------------
    def status(self) -> dict[str, Any]:
        return {"engine": self.name, "loaded_model": self.loaded_id, "load_seconds": self.load_seconds}

    def is_downloaded(self, spec: ModelSpec) -> bool:
        return True

    def download(self, spec: ModelSpec) -> None:
        return None

    def unload(self) -> None:
        with self.lock:
            self._unload()
            self.loaded_id = None
            release_memory()

    def _unload(self) -> None:
        pass

    def ensure_loaded(self, model_id: str) -> None:
        with self.lock:
            if self.loaded_id == model_id:
                return
            spec = TTS_MODELS.get(model_id) or STT_MODELS.get(model_id)
            if spec is None:
                raise EngineError(f"Unknown model {model_id!r}")
            if self.loaded_id is not None:
                log.info("Unloading %s before loading %s", self.loaded_id, model_id)
                self.unload()
            t0 = time.time()
            self._load(spec)
            self.loaded_id = model_id
            self.load_seconds = time.time() - t0
            log.info("Loaded %s in %.1fs", spec.repo, self.load_seconds)

    def _load(self, spec: ModelSpec) -> None:
        raise NotImplementedError

    # -- inference ------------------------------------------------------------
    def prepare_reference(self, ref_audio: Path) -> Any:
        """Load reference audio once per job so every chunk is conditioned identically."""
        return str(ref_audio)

    def synthesize(self, model_id: str, text: str, ref_audio: Any, ref_text: str,
                   params: SynthesisParams) -> tuple[np.ndarray, int]:
        raise NotImplementedError

    def transcribe(self, model_id: str, audio_path: Path, language: str | None = "en",
                   word_timestamps: bool = True) -> Transcript:
        raise NotImplementedError


class MLXEngine(BaseEngine):
    name = "mlx"

    def __init__(self) -> None:
        super().__init__()
        self._model: Any = None
        configure_mlx_limits(1.0)

    # Hugging Face cache helpers. Using local_files_only keeps the app fully
    # offline once models exist on disk.
    def _local_path(self, spec: ModelSpec) -> Path | None:
        from huggingface_hub import snapshot_download  # noqa: PLC0415

        try:
            return Path(snapshot_download(spec.repo, local_files_only=True))
        except Exception:
            return None

    def is_downloaded(self, spec: ModelSpec) -> bool:
        path = self._local_path(spec)
        return bool(path and any(path.glob("*.safetensors")))

    def download(self, spec: ModelSpec) -> None:
        from huggingface_hub import snapshot_download  # noqa: PLC0415

        snapshot_download(spec.repo)

    def _load(self, spec: ModelSpec) -> None:
        path = self._local_path(spec)
        if path is None:
            raise EngineError(
                f"Model {spec.repo} is not downloaded. Run: ./setup.sh --models "
                f"{'all' if spec.kind == 'tts' else spec.id} (or click Download in the model selector)."
            )
        if spec.kind == "tts":
            from mlx_audio.tts.utils import load_model  # noqa: PLC0415
        else:
            from mlx_audio.stt.utils import load_model  # noqa: PLC0415
        self._model = load_model(str(path))

    def _unload(self) -> None:
        self._model = None

    def prepare_reference(self, ref_audio: Path) -> Any:
        from mlx_audio.utils import load_audio  # noqa: PLC0415

        return load_audio(str(ref_audio), sample_rate=SAMPLE_RATE)

    def synthesize(self, model_id: str, text: str, ref_audio: Any, ref_text: str,
                   params: SynthesisParams) -> tuple[np.ndarray, int]:
        import mlx.core as mx  # noqa: PLC0415

        with self.lock:
            self.ensure_loaded(model_id)
            model = self._model
            mx.random.seed(int(params.seed))
            kwargs: dict[str, Any] = dict(
                text=text,
                ref_audio=ref_audio,
                ref_text=ref_text or None,
                lang_code=params.language,
                temperature=params.temperature,
                top_k=params.top_k,
                top_p=params.top_p,
                repetition_penalty=params.repetition_penalty,
                # Our chunks never contain newlines; keep mlx-audio from re-splitting.
                split_pattern="\n",
                verbose=False,
            )
            if params.max_tokens:
                kwargs["max_tokens"] = int(params.max_tokens)
            pieces = []
            sr = getattr(model, "sample_rate", SAMPLE_RATE)
            for result in model.generate(**kwargs):
                pieces.append(np.array(result.audio, dtype=np.float32).reshape(-1))
                sr = result.sample_rate
            if not pieces:
                raise EngineError("Model returned no audio")
            audio = np.concatenate(pieces)
            del pieces
            release_memory()
            return audio, int(sr)

    def transcribe(self, model_id: str, audio_path: Path, language: str | None = "en",
                   word_timestamps: bool = True) -> Transcript:
        with self.lock:
            self.ensure_loaded(model_id)
            out = self._model.generate(
                str(audio_path), language=language, word_timestamps=word_timestamps, verbose=False
            )
            words: list[dict[str, Any]] = []
            for seg in out.segments or []:
                for w in seg.get("words", []) or []:
                    words.append({"word": w["word"], "start": float(w["start"]), "end": float(w["end"])})
            release_memory()
            return Transcript(text=(out.text or "").strip(), language=out.language, words=words)


class FakeEngine(BaseEngine):
    """Deterministic stand-in: ~2.5 words/s of harmonic 'speech' per chunk."""

    name = "fake"

    def __init__(self, fail_texts: set[str] | None = None, delay: float = 0.0) -> None:
        super().__init__()
        self.fail_texts = fail_texts or set()
        self.delay = delay
        self.calls: list[str] = []

    def _load(self, spec: ModelSpec) -> None:
        time.sleep(self.delay)

    def synthesize(self, model_id: str, text: str, ref_audio: Any, ref_text: str,
                   params: SynthesisParams) -> tuple[np.ndarray, int]:
        with self.lock:
            self.ensure_loaded(model_id)
            self.calls.append(text)
            if self.delay:
                time.sleep(self.delay)
            if any(marker in text for marker in self.fail_texts):
                raise EngineError(f"Simulated failure for: {text[:30]}")
            rng = np.random.default_rng(params.seed)
            words = max(1, len(text.split()))
            dur = words / 2.5
            t = np.arange(int(dur * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
            f0 = 110 + 10 * rng.standard_normal()
            sig = sum(np.sin(2 * math.pi * f0 * k * t) / k for k in range(1, 6))
            env = 0.5 + 0.5 * np.sin(2 * math.pi * 4 * t) ** 2  # syllable-rate envelope
            audio = (0.2 * sig * env).astype(np.float32)
            return audio, SAMPLE_RATE

    def transcribe(self, model_id: str, audio_path: Path, language: str | None = "en",
                   word_timestamps: bool = True) -> Transcript:
        with self.lock:
            self.ensure_loaded(model_id)
            from .audio import probe_duration  # noqa: PLC0415

            # Spread a synthetic transcript over the real file length at
            # ~2.5 words/s, with a sentence end every 8 words.
            duration = probe_duration(audio_path)
            words = []
            n = max(1, int(duration * 2.5) - 1)
            for i in range(n):
                end_sentence = (i + 1) % 8 == 0 or i == n - 1
                words.append({"word": f" word{i}{'.' if end_sentence else ''}", "start": i * 0.4,
                              "end": i * 0.4 + 0.35})
            text = "".join(w["word"] for w in words).strip()
            return Transcript(text=text, language="en", words=words)


def create_engine(kind: str) -> BaseEngine:
    if kind == "fake":
        return FakeEngine()
    if kind == "mlx":
        try:
            import mlx.core  # noqa: F401, PLC0415
            import mlx_audio  # noqa: F401, PLC0415
        except ImportError as exc:
            raise EngineError(
                "mlx / mlx-audio are not installed. Run ./setup.sh on an Apple Silicon Mac."
            ) from exc
        return MLXEngine()
    raise EngineError(f"Unknown engine {kind!r}")
