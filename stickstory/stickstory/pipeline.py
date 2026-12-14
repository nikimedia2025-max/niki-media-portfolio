"""The whole chain: script -> storyboard -> voice -> images -> video -> CapCut draft.

Each step writes its result into the project folder and is skipped next time if the result
already exists, so a failed run can be resumed and any single image / voice line can be redone
by deleting its file.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from .config import ROOT, Settings, load_character
from . import writer, images, voice, render, capcut

PROJECTS = ROOT / "projects"


def slugify(text: str) -> str:
    t = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    t = re.sub(r"[^\w\s-]", "", t.encode("ascii", "ignore").decode()).strip().lower()
    return re.sub(r"[\s_-]+", "-", t)[:60] or "video"


class Project:
    def __init__(self, name: str, base: Path = PROJECTS):
        self.name = slugify(name)
        self.dir = base / self.name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.meta_path = self.dir / "project.json"
        self.meta = json.loads(self.meta_path.read_text(encoding="utf-8")) if self.meta_path.exists() else {}

    def save_meta(self):
        self.meta_path.write_text(json.dumps(self.meta, ensure_ascii=False, indent=1), encoding="utf-8")

    @property
    def script_path(self) -> Path:
        return self.dir / "script.txt"

    @property
    def storyboard_path(self) -> Path:
        return self.dir / "storyboard.json"

    def storyboard(self) -> dict:
        return json.loads(self.storyboard_path.read_text(encoding="utf-8"))

    def save_storyboard(self, sb: dict):
        self.storyboard_path.write_text(json.dumps(sb, ensure_ascii=False, indent=1), encoding="utf-8")

    def character(self):
        return load_character(self.meta["character"])


def run(project: Project, settings: Settings, *, character_dir: str | None = None,
        topic: str | None = None, script: str | None = None, minutes: float = 8,
        notes: str = "", keep_text: bool = True, steps: set[str] | None = None,
        stop_after_plan: bool = False, log=print) -> Path | None:
    steps = steps or {"script", "plan", "voice", "images", "render", "capcut"}
    if character_dir:
        project.meta["character"] = str(Path(character_dir).resolve())
        project.save_meta()
    if "character" not in project.meta:
        raise ValueError("No character: pass --character <folder>.")
    host = project.character()
    log(f"project: {project.dir}  |  character: {host.name} ({len(host.references)} reference images)")

    # 1. script
    if script is not None:
        new = script.strip() + "\n"
        old = project.script_path.read_text(encoding="utf-8") if project.script_path.exists() else None
        if old != new:
            project.script_path.write_text(new, encoding="utf-8")
            project.storyboard_path.unlink(missing_ok=True)  # new text -> new storyboard
    elif topic and "script" in steps and not project.script_path.exists():
        log("writing the script with Claude ...")
        text = writer.write_script(topic, host, settings, minutes=minutes, notes=notes)
        project.script_path.write_text(text + "\n", encoding="utf-8")
        keep_text = True
    if not project.script_path.exists() and not project.storyboard_path.exists():
        raise ValueError("No script: pass --script <file> or --topic '<idea>'.")

    # 2. storyboard
    if "plan" in steps and not project.storyboard_path.exists():
        log("planning shots with Claude ...")
        sb = writer.plan_storyboard(project.script_path.read_text(encoding="utf-8"), host,
                                    settings, keep_text=keep_text)
        project.save_storyboard(sb)
        log(f"storyboard: {len(sb['shots'])} shots -> {project.storyboard_path}")
    if stop_after_plan:
        return None
    sb = project.storyboard()

    # 3. voice (also measures every line, which sets the cut points)
    if "voice" in steps or "render" in steps:
        log(f"voice: {settings['voice']['provider']} / {settings['voice'].get('voice')}")
        voice.generate_voice(sb, settings, project.dir / "voice", log=log)
        project.save_storyboard(sb)

    # 4. images
    if "images" in steps:
        log(f"images: {settings['image']['provider']}")
        images.generate_images(sb, host, settings, project.dir / "images", log=log)

    # 5. edit
    final = None
    if "render" in steps:
        final = render.render_video(sb, project.dir, settings, log=log)

    # 6. CapCut
    if "capcut" in steps and settings["capcut"].get("make_draft", True):
        try:
            timeline = render.build_timeline(sb, settings.style)
            capcut.export_capcut(sb, timeline, project.dir, settings, project.name, log=log)
        except Exception as e:  # the MP4 is the main result; the draft is a bonus
            log(f"[warn] CapCut draft not written: {e}")
    return final
