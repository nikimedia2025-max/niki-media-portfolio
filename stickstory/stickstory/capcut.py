"""Export an editable CapCut project (draft) with the same timeline as final.mp4.

CapCut has no public editing API. What it does have is a local "drafts" folder: every project is
a folder with draft_content.json + draft_meta_info.json. We write such a folder (format from the
open-source pyJianYingDraft library), so the project appears in CapCut's project list with
images, camera keyframes, labels, the voice track and subtitles on separate tracks.

Experimental: CapCut changes its draft format between versions and some newer builds encrypt
drafts. If CapCut does not open the draft, use output/final.mp4 + subtitles.srt instead.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from .config import Settings


def default_drafts_dir() -> Path | None:
    home = Path.home()
    local = Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local"))
    candidates = [
        local / "CapCut/User Data/Projects/com.lveditor.draft",
        home / "Movies/CapCut/User Data/Projects/com.lveditor.draft",
        home / "Library/Containers/com.lemon.lvoverseas/Data/Movies/CapCut/User Data/Projects/com.lveditor.draft",
        local / "JianyingPro/User Data/Projects/com.lveditor.draft",
    ]
    for c in candidates:
        if c.is_dir():
            return c
    return None


def export_capcut(storyboard: dict, timeline: list[dict], project: Path, settings: Settings,
                  name: str, log=print) -> Path:
    try:
        import pyJianYingDraft as draft
        from pyJianYingDraft import KeyframeProperty as KP
    except ImportError as e:
        raise RuntimeError("pip install pyJianYingDraft  (needed for the CapCut export)") from e

    style = settings.style
    configured = settings["capcut"].get("drafts_dir")
    root = Path(configured) if configured else default_drafts_dir()
    if root is None:
        root = project / "output" / "capcut_drafts"
        log(f"CapCut drafts folder not found; writing to {root}. Copy the '{name}' folder "
            "into CapCut's drafts folder (see README).")
    root.mkdir(parents=True, exist_ok=True)

    folder = draft.DraftFolder(str(root))
    script = folder.create_draft(name, style["width"], style["height"], fps=style["fps"],
                                 allow_replace=True)
    assets = root / name / "assets"
    assets.mkdir(exist_ok=True)

    from pyJianYingDraft import TrackSpec, TrackType
    v_track = script.append_track(TrackSpec(TrackType.video, name="images"))
    a_track = script.append_track(TrackSpec(TrackType.audio, name="voice"))
    l_track = script.append_track(TrackSpec(TrackType.text, name="labels"))
    s_track = script.append_track(TrackSpec(TrackType.text, name="subtitles"))

    us = 1_000_000
    Z, P = style["zoom_amount"], style["pan_amount"]
    for shot, tl in zip(storyboard["shots"], timeline):
        img = assets / f"shot_{shot['id']:03d}.png"
        shutil.copy(project / "images" / img.name, img)
        fps = style["fps"]
        start = tl["start_frame"] * us // fps
        dur = (tl["start_frame"] + tl["frames"]) * us // fps - start
        seg = draft.VideoSegment(str(img), draft.Timerange(start, dur))
        m = shot.get("motion", "push_in")
        end = max(dur - 1, 1)
        if m == "pull_out":
            seg.add_keyframe(KP.uniform_scale, 0, 1 + Z).add_keyframe(KP.uniform_scale, end, 1.0)
        elif m in ("pan_left", "pan_right"):
            sgn = 1 if m == "pan_left" else -1
            seg.add_keyframe(KP.uniform_scale, 0, 1 + P * 2)
            seg.add_keyframe(KP.position_x, 0, -sgn * P).add_keyframe(KP.position_x, end, sgn * P)
        elif m == "pan_up":
            seg.add_keyframe(KP.uniform_scale, 0, 1 + P * 2)
            seg.add_keyframe(KP.position_y, 0, P).add_keyframe(KP.position_y, end, -P)
        elif m == "shake":
            seg.add_keyframe(KP.uniform_scale, 0, 1.05)
            step = 80_000
            for i, t in enumerate(range(0, end, step)):
                seg.add_keyframe(KP.position_x, t, 0.006 * (1 if i % 2 else -1))
        elif m == "hold":
            seg.add_keyframe(KP.uniform_scale, 0, 1.0).add_keyframe(KP.uniform_scale, end, 1.02)
        else:
            seg.add_keyframe(KP.uniform_scale, 0, 1.0).add_keyframe(KP.uniform_scale, end, 1 + Z)
        script.add_segment(seg, v_track)

        if shot.get("label"):
            delay = int(style["label_delay"] * us)
            text = draft.TextSegment(
                shot["label"].strip(), draft.Timerange(start + delay, max(dur - delay, 1)),
                style=draft.TextStyle(size=6.0, bold=True, color=(0.08, 0.08, 0.08)),
                background=draft.TextBackground(color="#FCF8E8", alpha=1.0, round_radius=0.2),
                border=draft.TextBorder(color=(0.1, 0.1, 0.1), width=20.0),
                clip_settings=draft.ClipSettings(transform_y=0.86))
            script.add_segment(text, l_track)

        a = start + int(tl["voice_offset"] * us)
        sub = draft.TextSegment(
            shot["narration"], draft.Timerange(a, max(int(tl["voice_sec"] * us), 1)),
            style=draft.TextStyle(size=7.0, color=(1.0, 1.0, 1.0), auto_wrapping=True,
                                  align=1, max_line_width=0.8),
            border=draft.TextBorder(color=(0.0, 0.0, 0.0), width=40.0),
            clip_settings=draft.ClipSettings(transform_y=-0.82))
        script.add_segment(sub, s_track)

    voice = assets / "narration.wav"
    shutil.copy(project / "output" / "narration.wav", voice)
    material = draft.AudioMaterial(str(voice))
    last = timeline[-1]
    total = min((last["start_frame"] + last["frames"]) * us // style["fps"], material.duration)
    audio = draft.AudioSegment(material, draft.Timerange(0, total))
    script.add_segment(audio, a_track)
    script.save()
    log(f"CapCut draft written: {root / name}")
    if sys.platform not in ("win32", "darwin"):
        log("Note: CapCut desktop runs on Windows/macOS; copy this folder there.")
    return root / name
