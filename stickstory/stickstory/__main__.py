"""Command line.

  python -m stickstory make  my-video --character characters/narrator --topic "Vì sao ..."
  python -m stickstory make  my-video --character characters/narrator --script my_script.txt
  python -m stickstory plan  my-video ...        (stop after the storyboard, to review it)
  python -m stickstory make  my-video            (continue / resume an existing project)
  python -m stickstory web                       (browser interface on http://127.0.0.1:7860)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import load_settings
from .pipeline import Project, run


def main(argv=None):
    ap = argparse.ArgumentParser(prog="stickstory", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["make", "plan", "images", "voice", "render", "capcut", "web"])
    ap.add_argument("name", nargs="?", help="project name (folder under projects/)")
    ap.add_argument("--character", help="folder with character.json + reference images")
    ap.add_argument("--topic", help="idea / topic: Claude writes the whole script")
    ap.add_argument("--script", help="text file with your own narration")
    ap.add_argument("--storyboard", help="use a ready storyboard.json (skips Claude)")
    ap.add_argument("--notes", default="", help="extra instructions for the script writer")
    ap.add_argument("--minutes", type=float, default=8, help="target length when writing from a topic")
    ap.add_argument("--polish", action="store_true", help="let Claude lightly polish your script")
    ap.add_argument("--config", help="config file (default: config.toml)")
    ap.add_argument("--image-provider", choices=["gemini", "openai", "placeholder"])
    ap.add_argument("--voice-provider", choices=["edge", "elevenlabs", "openai", "silent"])
    ap.add_argument("--voice", help="voice name / id, e.g. vi-VN-HoaiMyNeural")
    ap.add_argument("--subtitles", action="store_true", help="burn subtitles into the video")
    ap.add_argument("--port", type=int, default=7860)
    a = ap.parse_args(argv)

    overrides: dict = {}
    if a.image_provider:
        overrides.setdefault("image", {})["provider"] = a.image_provider
    if a.voice_provider:
        overrides.setdefault("voice", {})["provider"] = a.voice_provider
    if a.voice:
        overrides.setdefault("voice", {})["voice"] = a.voice
    if a.subtitles:
        overrides["style"] = {"burn_subtitles": True}
    settings = load_settings(a.config, overrides)

    if a.command == "web":
        from .web import serve
        serve(port=a.port, config=a.config)
        return
    if not a.name:
        ap.error("project name is required")

    script = Path(a.script).read_text(encoding="utf-8") if a.script else None
    project = Project(a.name)
    if a.storyboard:
        project.storyboard_path.write_text(Path(a.storyboard).read_text(encoding="utf-8"),
                                           encoding="utf-8")
    steps = {"make": None, "plan": {"script", "plan"}, "images": {"images"},
             "voice": {"voice"}, "render": {"voice", "render"}, "capcut": {"capcut"}}[a.command]
    out = run(project, settings, character_dir=a.character, topic=a.topic, script=script,
              minutes=a.minutes, notes=a.notes, keep_text=not a.polish, steps=steps,
              stop_after_plan=a.command == "plan")
    if out:
        print(f"\nDONE: {out}")


if __name__ == "__main__":
    sys.exit(main())
