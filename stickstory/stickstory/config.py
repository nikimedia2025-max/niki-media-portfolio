"""Settings: config.toml + .env + environment variables."""
from __future__ import annotations

import copy
import json
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .style import STYLE_PROFILE

ROOT = Path(__file__).resolve().parent.parent

DEFAULTS = {
    "language": "vi",
    "llm": {"model": "claude-opus-5-5", "effort": "high"},
    "image": {"provider": "placeholder", "model": "", "size": "1536x1024", "concurrency": 3},
    "voice": {"provider": "edge", "voice": "vi-VN-NamMinhNeural", "rate": "+0%", "pitch": "+0Hz",
              "model": ""},
    "music": {"file": "", "volume": 0.10},
    "capcut": {"drafts_dir": "", "make_draft": True},
    "style": {},
}


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


@dataclass
class Settings:
    data: dict
    style: dict = field(default_factory=dict)

    def __getitem__(self, key):
        return self.data[key]

    @property
    def language(self) -> str:
        return self.data["language"]


def load_settings(config_path: str | os.PathLike | None = None, overrides: dict | None = None) -> Settings:
    _load_dotenv(ROOT / ".env")
    data = copy.deepcopy(DEFAULTS)
    path = Path(config_path) if config_path else ROOT / "config.toml"
    if path.exists():
        with open(path, "rb") as f:
            data = _merge(data, tomllib.load(f))
    if overrides:
        data = _merge(data, overrides)
    style = dict(STYLE_PROFILE)
    style.update(data.get("style", {}))
    return Settings(data=data, style=style)


# ---------------------------------------------------------------- characters

@dataclass
class Character:
    id: str
    name: str
    description: str          # visual description, used in every image prompt
    personality: str = ""     # used by the script writer
    references: list[Path] = field(default_factory=list)
    is_host: bool = True


def load_character(folder: str | os.PathLike) -> Character:
    """A character is a folder with character.json and 1-4 reference images."""
    folder = Path(folder)
    meta_path = folder / "character.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    refs = sorted(p for p in folder.iterdir()
                  if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"})
    if not refs:
        raise FileNotFoundError(f"No reference image (.png/.jpg/.webp) in {folder}")
    return Character(
        id=meta.get("id", folder.name),
        name=meta.get("name", folder.name),
        description=meta.get("description", "the character shown in the reference image"),
        personality=meta.get("personality", ""),
        references=refs[:4],
        is_host=meta.get("is_host", True),
    )
