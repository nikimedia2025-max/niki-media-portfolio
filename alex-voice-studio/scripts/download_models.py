"""Download Alex AI Voice Studio models into the Hugging Face cache.

Usage: python scripts/download_models.py [primary|lite|all|<model-id> ...]
After download the app loads models with local_files_only=True (offline).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from huggingface_hub import snapshot_download  # noqa: E402

from app.config import STT_MODELS, TTS_MODELS  # noqa: E402

GROUPS = {
    "primary": ["qwen3-1.7b", "whisper-small"],
    "lite": ["qwen3-0.6b", "whisper-small"],
    "all": ["qwen3-1.7b", "qwen3-0.6b", "whisper-small"],
}


def main(argv: list[str]) -> int:
    wanted: list[str] = []
    for arg in argv or ["primary"]:
        wanted += GROUPS.get(arg, [arg])
    specs = {**TTS_MODELS, **STT_MODELS}
    for mid in dict.fromkeys(wanted):
        spec = specs.get(mid)
        if spec is None:
            print(f"Unknown model '{mid}'. Choose from: {', '.join(list(GROUPS) + list(specs))}")
            return 2
        print(f"==> {spec.repo} (~{spec.size_gb} GB)")
        path = snapshot_download(spec.repo)
        print(f"    cached at {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
