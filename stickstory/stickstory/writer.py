"""Script writing and storyboard planning with Claude."""
from __future__ import annotations

import json
import re

from .config import Character, Settings
from .style import ART_STYLE, MOTIONS, SHOT_TYPES, STORY_RULES

LANG_NAMES = {"vi": "Vietnamese (tiếng Việt, natural spoken style)", "en": "English"}

STORYBOARD_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["title", "shots"],
    "properties": {
        "title": {"type": "string"},
        "shots": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["narration", "type", "image_prompt", "host_in_shot", "pose", "label",
                             "motion", "paragraph_end", "reuse_previous_image"],
                "properties": {
                    "narration": {"type": "string"},
                    "type": {"type": "string", "enum": list(SHOT_TYPES)},
                    "image_prompt": {"type": "string"},
                    "host_in_shot": {"type": "boolean"},
                    "pose": {"type": "string"},
                    "label": {"type": "string"},
                    "motion": {"type": "string", "enum": MOTIONS},
                    "paragraph_end": {"type": "boolean"},
                    "reuse_previous_image": {"type": "boolean"},
                },
            },
        },
    },
}


class WriterError(RuntimeError):
    pass


def _client():
    try:
        import anthropic
    except ImportError as e:  # pragma: no cover
        raise WriterError("Package 'anthropic' is missing: pip install -r requirements.txt") from e
    return anthropic.Anthropic()


def _call_claude(settings: Settings, system: str, user: str, schema: dict | None = None) -> str:
    """One streamed request; returns the text of the answer."""
    client = _client()
    output_config: dict = {"effort": settings["llm"].get("effort", "high")}
    if schema:
        output_config["format"] = {"type": "json_schema", "schema": schema}
    try:
        with client.beta.messages.stream(
            model=settings["llm"]["model"],
            max_tokens=64000,
            thinking={"type": "adaptive"},
            output_config=output_config,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=system,
            messages=[{"role": "user", "content": user}],
        ) as stream:
            msg = stream.get_final_message()
    except TypeError as e:  # raised by the SDK when no credentials are configured
        if "authentication" in str(e).lower():
            raise WriterError("No Claude credentials: put ANTHROPIC_API_KEY=... in the .env file.") from e
        raise
    if msg.stop_reason == "refusal":
        detail = getattr(msg, "stop_details", None)
        raise WriterError(f"Claude declined this request ({getattr(detail, 'category', None)}). "
                          "Rephrase the topic or script.")
    if msg.stop_reason == "max_tokens":
        raise WriterError("The answer was cut off (max_tokens). Split the script into shorter parts.")
    return "".join(b.text for b in msg.content if b.type == "text")


# ---------------------------------------------------------------- 1. script

def write_script(topic: str, character: Character, settings: Settings, minutes: float = 8,
                 notes: str = "") -> str:
    """Topic or rough idea -> full narration, paragraphs separated by blank lines."""
    words = int(minutes * (150 if settings.language == "en" else 165))
    system = (
        "You write narration for animated stickman explainer videos for YouTube.\n\n" + STORY_RULES +
        f"\nThe host character is {character.name}: {character.personality or 'curious, warm, a bit funny'}. "
        "The host speaks in first person to the viewer.\n"
        f"Write in {LANG_NAMES.get(settings.language, settings.language)}.\n"
        "Output ONLY the narration text: no headings, no stage directions, no emoji, no markdown. "
        "Separate idea blocks (paragraphs) with one blank line. Facts must be accurate; when a "
        "claim is uncertain, say so in the narration the way a careful science channel would."
    )
    user = f"Topic / idea:\n{topic}\n\nTarget length: about {words} words ({minutes:g} minutes)."
    if notes:
        user += f"\n\nExtra notes from the creator:\n{notes}"
    return _call_claude(settings, system, user).strip()


# ---------------------------------------------------------------- 2. storyboard

def _chunks(paragraphs: list[str], max_words: int = 1400) -> list[list[str]]:
    out, cur, n = [], [], 0
    for p in paragraphs:
        w = len(p.split())
        if cur and n + w > max_words:
            out.append(cur)
            cur, n = [], 0
        cur.append(p)
        n += w
    if cur:
        out.append(cur)
    return out


def plan_storyboard(script: str, character: Character, settings: Settings,
                    keep_text: bool = True) -> dict:
    """Narration -> list of shots (one picture per sentence or half sentence)."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", script.strip()) if p.strip()]
    if not paragraphs:
        raise WriterError("The script is empty.")
    target = settings.style["target_shot_seconds"]
    shot_types = "\n".join(f"- {k}: {v}" for k, v in SHOT_TYPES.items())
    system = (
        "You are the storyboard artist and editor of an animated stickman explainer channel.\n\n"
        + STORY_RULES +
        f"\nArt style of every picture: {ART_STYLE}\n\n"
        f"The fixed host character: {character.name} - {character.description}. Whenever the host "
        "is in a shot set host_in_shot=true and describe the pose/expression in 'pose'; the image "
        "model receives the host's reference pictures, so do not redescribe the host's look.\n\n"
        f"Shot types:\n{shot_types}\n\n"
        "Rules for each shot:\n"
        f"- narration: the words spoken during this shot, about {target:g} seconds of speech "
        "(one sentence or half of a long sentence). Split long sentences at natural breath points.\n"
        "- image_prompt: a concrete, visual description in English of ONE drawable moment: "
        "subject, action, expression, setting, key props, camera framing. No abstract words. "
        "Write text inside the picture only when essential, and quote it exactly.\n"
        "- label: a short on-screen tag (UPPERCASE, max 5 words) for a number, date, name or key "
        "term said in this shot; empty string otherwise. Use it in roughly 1 shot out of 6. "
        "Write the label in the narration's language.\n"
        "- motion: push_in (default, calm), pull_out (reveal / ending), pan_left/pan_right/pan_up "
        "(wide landscapes, travel, time passing), hold (diagrams with labels), shake (panic, "
        "impact, explosion).\n"
        "- paragraph_end: true on the last shot of an idea block (a longer pause follows).\n"
        "- reuse_previous_image: true when the narration continues on exactly the same picture "
        "(for example the same picture again with a label added). Then image_prompt may be short.\n"
        "- Alternate: roughly every 4-8 scene shots, cut to the host on white reacting, asking or "
        "joking. Open with the strongest hook image."
    )
    shots: list[dict] = []
    title = ""
    for i, chunk in enumerate(_chunks(paragraphs)):
        context = ""
        if shots:
            tail = shots[-3:]
            context = ("Continuity: the previous shots were:\n" +
                       "\n".join(f"- [{s['type']}] {s['image_prompt']}" for s in tail) + "\n\n")
        text_rule = ("Use the narration EXACTLY as written: every word, in order, nothing added or "
                     "removed; only split it into shots." if keep_text else
                     "You may lightly polish the wording for speech, keeping the meaning.")
        user = (f"{context}{text_rule}\nParagraphs are separated by blank lines.\n\n"
                "NARRATION:\n" + "\n\n".join(chunk))
        raw = _call_claude(settings, system, user, STORYBOARD_SCHEMA)
        data = json.loads(raw)
        title = title or data.get("title", "")
        shots.extend(data["shots"])
        if keep_text:
            _check_text(chunk, data["shots"], part=i + 1)
    for n, s in enumerate(shots, 1):
        s["id"] = n
    if shots:
        shots[0]["reuse_previous_image"] = False
        shots[-1]["paragraph_end"] = True
    return {"title": title, "language": settings.language, "host": character.id, "shots": shots}


def _norm(t: str) -> str:
    return re.sub(r"\W+", " ", t.lower()).strip()


def _check_text(chunk: list[str], shots: list[dict], part: int) -> None:
    src, got = _norm(" ".join(chunk)), _norm(" ".join(s["narration"] for s in shots))
    if src != got:
        a, b = set(src.split()), set(got.split())
        missing = list(a - b)[:8]
        print(f"[warn] part {part}: storyboard narration differs from your script "
              f"(missing words e.g. {missing}). Check storyboard.json before rendering.")
