"""Central configuration for Alex AI Voice Studio.

Everything can be overridden with environment variables so that tests and
power users can relocate data without touching code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _env_path(name: str, default: Path) -> Path:
    value = os.environ.get(name)
    return Path(value).expanduser().resolve() if value else default


@dataclass(frozen=True)
class ModelSpec:
    id: str
    repo: str
    label: str
    size_gb: float
    description: str
    kind: str = "tts"


TTS_MODELS: dict[str, ModelSpec] = {
    "qwen3-1.7b": ModelSpec(
        id="qwen3-1.7b",
        repo="mlx-community/Qwen3-TTS-12Hz-1.7B-Base-8bit",
        label="Qwen3-TTS 1.7B · Studio",
        size_gb=3.1,
        description="Primary model. Best voice similarity and prosody.",
    ),
    "qwen3-0.6b": ModelSpec(
        id="qwen3-0.6b",
        repo="mlx-community/Qwen3-TTS-12Hz-0.6B-Base-8bit",
        label="Qwen3-TTS 0.6B · Fast",
        size_gb=2.0,
        description="Lightweight model. Faster, lower memory, slightly less natural.",
    ),
}

STT_MODELS: dict[str, ModelSpec] = {
    "whisper-small": ModelSpec(
        id="whisper-small",
        repo="mlx-community/whisper-small-asr-fp16",
        label="Whisper small (fp16)",
        size_gb=0.5,
        description="Used for reference transcription and SRT word timing.",
        kind="stt",
    ),
    "whisper-turbo": ModelSpec(
        id="whisper-turbo",
        repo="mlx-community/whisper-large-v3-turbo-asr-fp16",
        label="Whisper large-v3 turbo (fp16)",
        size_gb=1.6,
        description="More accurate transcription, larger download.",
        kind="stt",
    ),
}


@dataclass
class Settings:
    data_dir: Path
    host: str
    port: int
    engine: str  # "mlx" or "fake" (fake is for tests / non-Mac development)
    default_model: str
    stt_model: str
    frontend_dist: Path
    assets_dir: Path
    access_key: str | None = None  # required for non-localhost clients (LAN mode)

    @property
    def db_path(self) -> Path:
        return self.data_dir / "studio.sqlite3"

    @property
    def voices_dir(self) -> Path:
        return self.data_dir / "voices"

    @property
    def jobs_dir(self) -> Path:
        return self.data_dir / "jobs"

    @property
    def outputs_dir(self) -> Path:
        return self.data_dir / "outputs"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.voices_dir, self.jobs_dir, self.outputs_dir, self.uploads_dir):
            d.mkdir(parents=True, exist_ok=True)


def load_settings() -> Settings:
    return Settings(
        data_dir=_env_path("ALEX_DATA_DIR", PROJECT_ROOT / "data"),
        host=os.environ.get("ALEX_HOST", "127.0.0.1"),
        port=int(os.environ.get("ALEX_PORT", "8765")),
        engine=os.environ.get("ALEX_ENGINE", "mlx"),
        default_model=os.environ.get("ALEX_DEFAULT_MODEL", "qwen3-1.7b"),
        stt_model=os.environ.get("ALEX_STT_MODEL", "whisper-small"),
        frontend_dist=_env_path("ALEX_FRONTEND_DIST", PROJECT_ROOT / "frontend" / "dist"),
        assets_dir=PROJECT_ROOT / "assets",
        access_key=os.environ.get("ALEX_ACCESS_KEY") or None,
    )


# Generation defaults. Qwen3-TTS codec runs at 12.5 audio tokens per second.
CODEC_TOKENS_PER_SECOND = 12.5
SAMPLE_RATE = 24000
DEFAULT_CHUNK_CHARS = 400
MIN_CHUNK_CHARS = 80
MAX_CHUNK_CHARS = 1200
# Average documentary narration pace (words per minute) used for estimates
# and for sanity-checking generated segment durations.
NARRATION_WPM = 150
MAX_SEGMENT_ATTEMPTS = 3
