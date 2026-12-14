"""Image generation with a fixed character (reference images sent on every call)."""
from __future__ import annotations

import base64
import io
import mimetypes
import os
import textwrap
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

from .config import Character, Settings
from .style import ART_STYLE, NARRATOR_BACKGROUND

TYPE_HINTS = {
    "narrator": NARRATOR_BACKGROUND,
    "diagram": "Plain white background, simple hand-drawn diagram, generous white space.",
    "space": "Dark navy blue starry space background with small hand-drawn stars.",
    "scene": "",
}


class ImageError(RuntimeError):
    pass


def build_prompt(shot: dict, host: Character) -> str:
    parts = [ART_STYLE, TYPE_HINTS.get(shot["type"], "")]
    parts.append("Picture: " + shot["image_prompt"])
    if shot.get("host_in_shot") or shot["type"] == "narrator":
        parts.append(
            f"The character {host.name} from the reference image(s) is in this picture"
            f"{', ' + shot['pose'] if shot.get('pose') else ''}. Draw {host.name} exactly like the "
            f"reference: same head, hair, face style, colours, outfit and proportions "
            f"({host.description}). Only the pose and expression change.")
    parts.append("Wide 16:9 landscape frame. No captions, subtitles, logos or watermarks; "
                 "do not write any text unless the picture description quotes it.")
    return "\n".join(p for p in parts if p)


def fit_16x9(data: bytes, w: int, h: int) -> Image.Image:
    img = Image.open(io.BytesIO(data)).convert("RGB")
    scale = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    left, top = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((left, top, left + w, top + h))


# ---------------------------------------------------------------- providers

def _gemini(prompt: str, refs: list[Path], cfg: dict) -> bytes:
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        raise ImageError("GEMINI_API_KEY is not set (.env).")
    model = cfg.get("model") or "gemini-2.5-flash-image"
    parts = [{"inline_data": {"mime_type": mimetypes.guess_type(r)[0] or "image/png",
                              "data": base64.b64encode(r.read_bytes()).decode()}} for r in refs]
    parts.append({"text": prompt})
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseModalities": ["IMAGE"],
                                 "imageConfig": {"aspectRatio": "16:9"}}}
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        headers={"x-goog-api-key": key}, json=body, timeout=300)
    if r.status_code != 200:
        raise ImageError(f"Gemini {r.status_code}: {r.text[:400]}")
    for cand in r.json().get("candidates", []):
        for p in cand.get("content", {}).get("parts", []):
            blob = p.get("inlineData") or p.get("inline_data")
            if blob:
                return base64.b64decode(blob["data"])
    raise ImageError(f"Gemini returned no image: {r.text[:400]}")


def _openai(prompt: str, refs: list[Path], cfg: dict) -> bytes:
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise ImageError("OPENAI_API_KEY is not set (.env).")
    model = cfg.get("model") or "gpt-image-1"
    headers = {"Authorization": f"Bearer {key}"}
    data = {"model": model, "prompt": prompt, "size": cfg.get("size", "1536x1024"), "n": "1"}
    if refs:
        files = [("image[]", (r.name, r.read_bytes(), mimetypes.guess_type(r)[0] or "image/png"))
                 for r in refs]
        r = requests.post("https://api.openai.com/v1/images/edits", headers=headers,
                          data=data, files=files, timeout=300)
    else:
        r = requests.post("https://api.openai.com/v1/images/generations", headers=headers,
                          json=data | {"n": 1}, timeout=300)
    if r.status_code != 200:
        raise ImageError(f"OpenAI {r.status_code}: {r.text[:400]}")
    item = r.json()["data"][0]
    if item.get("b64_json"):
        return base64.b64decode(item["b64_json"])
    return requests.get(item["url"], timeout=120).content


def _font(px: int, bold: bool = False):
    for name in (["DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf"] if bold else
                 ["DejaVuSans.ttf", "arial.ttf", "Arial.ttf"]):
        for base in ["", "/usr/share/fonts/truetype/dejavu/", "C:/Windows/Fonts/",
                     "/Library/Fonts/", "/System/Library/Fonts/Supplemental/"]:
            try:
                return ImageFont.truetype(base + name, px)
            except OSError:
                continue
    return ImageFont.load_default()


def _placeholder(prompt: str, shot: dict, host: Character, w: int, h: int) -> Image.Image:
    """Offline stand-in so the whole pipeline can be tested without any image API."""
    bg = {"narrator": (255, 255, 255), "diagram": (255, 255, 255), "space": (30, 36, 72)}
    img = Image.new("RGB", (w, h), bg.get(shot["type"], (180, 220, 240)))
    d = ImageDraw.Draw(img)
    if shot["type"] == "scene":
        d.rectangle([0, int(h * .68), w, h], fill=(222, 205, 160), outline="black", width=4)
    ink = (240, 240, 240) if shot["type"] == "space" else (0, 0, 0)
    if shot.get("host_in_shot") or shot["type"] == "narrator":
        ref = Image.open(host.references[0]).convert("RGBA")
        ref.thumbnail((int(h * .5), int(h * .5)))
        img.paste(ref, ((w - ref.width) // 2, int(h * .3)), ref)
    text = f"#{shot['id']} [{shot['type']}]  {shot['image_prompt']}"
    d.multiline_text((60, 50), "\n".join(textwrap.wrap(text, 70)[:5]), fill=ink, font=_font(34))
    return img


# ---------------------------------------------------------------- public

def generate_images(storyboard: dict, host: Character, settings: Settings, out_dir: Path,
                    log=print, force: bool = False) -> None:
    """Writes images/shot_###.png. Existing files are kept (resume / regenerate by deleting)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = settings["image"]
    provider = cfg["provider"]
    w, h = settings.style["width"], settings.style["height"]
    shots = storyboard["shots"]

    def path(s):
        return out_dir / f"shot_{s['id']:03d}.png"

    # resolve reuse chains: a shot that reuses points at the last shot with its own picture
    owner = {}
    last = None
    for s in shots:
        if s.get("reuse_previous_image") and last is not None:
            owner[s["id"]] = owner[last]
        else:
            owner[s["id"]] = s["id"]
        last = s["id"]
    by_id = {s["id"]: s for s in shots}

    def one(s):
        p = path(s)
        if p.exists() and not force:
            return
        if owner[s["id"]] != s["id"]:
            return  # copied after the owner is generated
        prompt = build_prompt(s, host)
        uses_host = s.get("host_in_shot") or s["type"] == "narrator"
        refs = host.references if uses_host else []
        for attempt in range(3):
            try:
                if provider == "placeholder":
                    img = _placeholder(prompt, s, host, w, h)
                elif provider == "gemini":
                    img = fit_16x9(_gemini(prompt, refs, cfg), w, h)
                elif provider == "openai":
                    img = fit_16x9(_openai(prompt, refs, cfg), w, h)
                else:
                    raise ImageError(f"Unknown image provider '{provider}'")
                img.save(p)
                log(f"image {p.name} ok")
                return
            except ImageError as e:
                log(f"image {p.name} attempt {attempt + 1} failed: {e}")
                if attempt == 2:
                    raise

    with ThreadPoolExecutor(max_workers=max(1, int(cfg.get("concurrency", 3)))) as ex:
        list(ex.map(one, shots))
    for s in shots:
        src = owner[s["id"]]
        if src != s["id"] and (force or not path(s).exists()):
            path(s).write_bytes(path(by_id[src]).read_bytes())
