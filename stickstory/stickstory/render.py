"""Edit the video with ffmpeg: timing from the voice, camera motion per shot, labels, hard cuts."""
from __future__ import annotations

import json
import os
import subprocess
import textwrap
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw

from .config import Settings
from .images import _font


def _run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {' '.join(cmd[:6])} ...\n{p.stderr[-1500:]}")


# ---------------------------------------------------------------- timing

def build_timeline(storyboard: dict, style: dict) -> list[dict]:
    """Start/length of every shot, snapped to whole frames so audio and video never drift."""
    fps = style["fps"]
    t = 0.0
    timeline = []
    shots = storyboard["shots"]
    for i, s in enumerate(shots):
        lead = style["intro_silence"] if i == 0 else 0.0
        gap = style["paragraph_gap"] if s.get("paragraph_end") else style["sentence_gap"]
        if i == len(shots) - 1:
            gap = style["outro_silence"]
        dur = max(style["min_shot_seconds"], lead + s["voice_sec"] + gap)
        start_f, end_f = round(t * fps), round((t + dur) * fps)
        timeline.append({"id": s["id"], "start": start_f / fps, "start_frame": start_f, "frames": end_f - start_f,
                         "duration": (end_f - start_f) / fps, "voice_offset": lead,
                         "voice_sec": s["voice_sec"]})
        t += dur
    return timeline


# ---------------------------------------------------------------- overlays

def render_label(text: str, style: dict, path: Path) -> tuple[int, int]:
    font = _font(style["label_font_px"], bold=True)
    tmp = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    l, t, r, b = tmp.textbbox((0, 0), text, font=font)
    pad_x, pad_y = 18, 10
    w, h = r - l + pad_x * 2, b - t + pad_y * 2
    img = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([4, 4, w + 3, h + 3], radius=6, fill=style["label_bg"] + (255,),
                        outline=style["label_border"] + (255,), width=3)
    d.text((4 + pad_x - l, 4 + pad_y - t), text, font=font, fill=style["label_fg"] + (255,))
    img.save(path)
    return img.size


def render_subtitle(text: str, style: dict, path: Path) -> tuple[int, int]:
    font = _font(44, bold=True)
    lines = textwrap.wrap(text, 52)[:3]
    tmp = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    boxes = [tmp.textbbox((0, 0), ln, font=font, stroke_width=4) for ln in lines]
    w = max(b[2] - b[0] for b in boxes) + 20
    lh = max(b[3] - b[1] for b in boxes) + 12
    img = Image.new("RGBA", (w, lh * len(lines) + 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, (ln, b) in enumerate(zip(lines, boxes)):
        x = (w - (b[2] - b[0])) // 2 - b[0]
        d.text((x, 5 + i * lh - b[1]), ln, font=font, fill="white", stroke_width=4,
               stroke_fill="black")
    img.save(path)
    return img.size


# ---------------------------------------------------------------- motion

def motion_filter(motion: str, frames: int, style: dict) -> str:
    """zoompan on a 2x upscaled still: smooth sub-pixel camera moves at the output size."""
    w, h, fps = style["width"], style["height"], style["fps"]
    n = max(frames - 1, 1)
    p = f"(on/{n})"
    e = f"({p}*{p}*(3-2*{p}))"          # smoothstep ease-in-out
    Z, P = style["zoom_amount"], style["pan_amount"]
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if motion == "pull_out":
        z, x, y = f"{1 + Z}-{Z}*{e}", cx, cy
    elif motion in ("pan_left", "pan_right", "pan_up"):
        zz = 1 + P * 2
        z = f"{zz}"
        prog = e if motion != "pan_left" else f"(1-{e})"
        x = f"(iw-iw/zoom)*{prog}" if motion != "pan_up" else cx
        y = f"(ih-ih/zoom)*(1-{e})" if motion == "pan_up" else cy
    elif motion == "hold":
        z, x, y = f"1+0.02*{p}", cx, cy
    elif motion == "shake":
        a = style["shake_px"] * 2
        z = "1.05"
        x = f"{cx}+{a}*(sin(on*1.9)+0.6*sin(on*4.3))"
        y = f"{cy}+{a}*(cos(on*2.3)+0.6*sin(on*3.7))"
    else:  # push_in
        z, x, y = f"1+{Z}*{e}", cx, cy
    return (f"scale={w * 2}:{h * 2}:flags=lanczos,"
            f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={w}x{h}:fps={fps}")


def render_clip(shot: dict, tl: dict, image: Path, out: Path, work: Path, style: dict,
                subtitles: bool) -> None:
    fps = style["fps"]
    inputs = ["-i", str(image)]
    chain = f"[0:v]{motion_filter(shot.get('motion', 'push_in'), tl['frames'], style)},setsar=1[v0]"
    last, k = "v0", 1
    if shot.get("label"):
        lp = work / f"label_{shot['id']:03d}.png"
        render_label(shot["label"].strip(), style, lp)
        inputs += ["-i", str(lp)]
        chain += (f";[{last}][{k}:v]overlay=x=(W-w)/2:y={style['label_top_px']}:"
                  f"enable='gte(t,{style['label_delay']})'[v{k}]")
        last, k = f"v{k}", k + 1
    if subtitles:
        sp = work / f"sub_{shot['id']:03d}.png"
        render_subtitle(shot["narration"], style, sp)
        a, b = tl["voice_offset"], tl["voice_offset"] + tl["voice_sec"]
        inputs += ["-i", str(sp)]
        chain += (f";[{last}][{k}:v]overlay=x=(W-w)/2:y=H-h-60:"
                  f"enable='between(t,{a:.3f},{b:.3f})'[v{k}]")
        last, k = f"v{k}", k + 1
    _run(["ffmpeg", "-loglevel", "error", "-y", *inputs, "-filter_complex", chain,
          "-map", f"[{last}]", "-frames:v", str(tl["frames"]), "-r", str(fps),
          "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
          "-g", str(fps * 2), str(out)])


# ---------------------------------------------------------------- audio

def build_narration(storyboard: dict, timeline: list[dict], voice_dir: Path, work: Path) -> Path:
    parts = []
    for s, tl in zip(storyboard["shots"], timeline):
        src = voice_dir / f"shot_{s['id']:03d}.wav"
        dst = work / f"pad_{s['id']:03d}.wav"
        delay = int(tl["voice_offset"] * 1000)
        _run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-af",
              f"adelay={delay},apad,atrim=0:{tl['duration']:.6f}", "-ar", "48000", "-ac", "1",
              "-c:a", "pcm_s16le", str(dst)])
        parts.append(dst)
    lst = work / "audio_list.txt"
    lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in parts), encoding="utf-8")
    out = work / "narration.wav"
    _run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
          "-c", "copy", str(out)])
    return out


def _srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def write_srt(storyboard: dict, timeline: list[dict], path: Path) -> None:
    rows = []
    for i, (s, tl) in enumerate(zip(storyboard["shots"], timeline), 1):
        a = tl["start"] + tl["voice_offset"]
        rows.append(f"{i}\n{_srt_time(a)} --> {_srt_time(a + tl['voice_sec'])}\n{s['narration']}\n")
    path.write_text("\n".join(rows), encoding="utf-8")


# ---------------------------------------------------------------- main

def render_video(storyboard: dict, project: Path, settings: Settings, log=print) -> Path:
    style = settings.style
    images, voice = project / "images", project / "voice"
    work, out_dir = project / "work", project / "output"
    clips = work / "clips"
    for d in (work, out_dir, clips):
        d.mkdir(parents=True, exist_ok=True)

    timeline = build_timeline(storyboard, style)
    (out_dir / "timeline.json").write_text(json.dumps(timeline, indent=1), encoding="utf-8")
    subtitles = bool(style.get("burn_subtitles"))

    def clip(pair):
        s, tl = pair
        out = clips / f"shot_{s['id']:03d}.mp4"
        render_clip(s, tl, images / f"shot_{s['id']:03d}.png", out, work, style, subtitles)
        log(f"clip {out.name} ({tl['duration']:.2f}s, {s.get('motion')}) ok")
        return out

    workers = max(1, (os.cpu_count() or 2) // 2)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        paths = list(ex.map(clip, zip(storyboard["shots"], timeline)))

    lst = work / "video_list.txt"
    lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in paths), encoding="utf-8")
    silent = work / "video_only.mp4"
    _run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
          "-c", "copy", str(silent)])

    narration = build_narration(storyboard, timeline, voice, work)
    final = out_dir / "final.mp4"
    music = settings["music"].get("file")
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(narration)]
    if music and Path(music).exists():
        vol = settings["music"].get("volume", 0.1)
        cmd += ["-stream_loop", "-1", "-i", music, "-filter_complex",
                f"[2:a]volume={vol},aformat=channel_layouts=stereo[m];"
                f"[1:a]aformat=channel_layouts=stereo,asplit=2[n][sc];"
                f"[m][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck];"
                f"[n][duck]amix=inputs=2:duration=first:normalize=0[a]",
                "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
            "-movflags", "+faststart", str(final)]
    _run(cmd)
    (out_dir / "narration.wav").write_bytes(narration.read_bytes())
    write_srt(storyboard, timeline, out_dir / "subtitles.srt")
    total = timeline[-1]["start"] + timeline[-1]["duration"]
    log(f"video done: {final} ({total / 60:.1f} min, {len(timeline)} shots)")
    return final
