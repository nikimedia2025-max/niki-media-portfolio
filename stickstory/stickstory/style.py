"""Style profile measured from the reference video (stickman explainer, 19m23s, 1080p 24fps).

Every number here came from analysing the reference file with ffmpeg
(scene-cut detection, silence detection) and from looking at its frames.
Change them in config.toml ([style] section) rather than here.
"""

STYLE_PROFILE = {
    # ---- canvas -------------------------------------------------------
    "width": 1920,
    "height": 1080,
    "fps": 24,
    # ---- pacing (measured) -------------------------------------------
    # 305 shots in 1163 s: mean 3.8 s, median 3.6 s, min 1.2 s, max 16 s.
    "target_shot_seconds": 3.6,
    "min_shot_seconds": 1.2,
    "max_shot_seconds": 8.0,
    # Narration pauses: ~0.40-0.50 s between sentences, ~0.90-1.0 s at the
    # end of a paragraph / idea block (one long pause roughly every 30-40 s).
    "sentence_gap": 0.42,
    "paragraph_gap": 0.92,
    # Lead-in silence before the very first word, tail after the last.
    "intro_silence": 0.3,
    "outro_silence": 1.2,
    # ---- editing ------------------------------------------------------
    # Cuts are hard cuts (no crossfades / wipes) - checked frame by frame.
    "transition": "cut",
    # Inside a shot the still image is never fully static: slow push-in of
    # ~5-8 % over the shot, sometimes a pull-out or a small pan; panicky
    # moments get a small shake.
    "zoom_amount": 0.07,
    "pan_amount": 0.05,
    "shake_px": 6,
    # Label tags ("165 MILLION YEARS", names, numbers) pop in ~0.3 s after
    # the shot starts, small, top-centre, black uppercase text in a cream
    # box with a dark outline.
    "label_delay": 0.3,
    "label_font_px": 34,
    "label_top_px": 42,
    "label_bg": (252, 248, 232),
    "label_fg": (20, 20, 20),
    "label_border": (25, 25, 25),
    # No burned-in subtitles in the reference; SRT is always exported anyway.
    "burn_subtitles": False,
}

# Art direction, written from the reference frames. It is sent with every
# image request so all shots match.
ART_STYLE = (
    "Hand-drawn 2D cartoon explainer illustration, clean thick black outlines, flat colours with "
    "very light shading, simple shapes, slightly wobbly marker lines, no gradients, no 3D, no "
    "photorealism, no text unless asked. Humans are stick figures with big round white heads, "
    "dot eyes and simple expressive mouths, thin black stick limbs. Backgrounds are simple: soft "
    "pastel sky, puffy cartoon clouds with black outlines, rolling hills, a few trees or props, "
    "plain beige ground. Animals and objects are cute, rounded, expressive, big googly eyes when "
    "surprised. Composition is wide 16:9, subject clearly readable, lots of empty space."
)

NARRATOR_BACKGROUND = (
    "Pure plain white background, nothing else in the frame, the character standing in the centre, "
    "full body visible, small in frame (about 40 % of the frame height), lots of white space."
)

# Shot types the planner may use, and what each one is for.
SHOT_TYPES = {
    "narrator": "The fixed host character alone on a pure white background, reacting (thinking, "
                "smiling, surprised, explaining). Used for questions, reflections, jokes, transitions.",
    "scene": "A full illustrated scene (landscape, animals, people, events) that shows what the "
             "narration describes. The bulk of the video.",
    "diagram": "Simple drawn diagram on white: icons side by side, comparisons, a network, a "
               "timeline, a jar of water, a map. Used for explaining a concept or numbers.",
    "space": "Dark navy starry space background (planets, asteroids, Earth from orbit).",
}

MOTIONS = ["push_in", "pull_out", "pan_left", "pan_right", "pan_up", "hold", "shake"]

# How the reference tells its story (from the transcript + shot list).
STORY_RULES = """\
Storytelling style to imitate (measured from the reference channel):
1. HOOK in the first 15 seconds: a surprising comparison or paradox that sets up a big "why?"
   question (e.g. "Humans went from stone tools to the Moon in a blink. Dinosaurs had 165 million
   years. So why didn't they ever build anything?"). Ask the question explicitly.
2. Talk directly to the viewer in a casual, curious, slightly humorous tone, like a smart friend.
   Short sentences. Concrete images instead of abstractions. Everyday analogies ("a brain is like
   a pizza budget...").
3. Structure: hook -> the obvious answer and why it is wrong -> 3 to 6 "clues" or chapters, each
   introducing one idea, often through a real researcher, a number or an experiment -> a twist ->
   the satisfying answer -> a reflective ending that turns the question back on us.
4. Every idea is shown, not told: each sentence maps to one picture. Numbers, names and dates get
   a small label tag on screen.
5. The host character cuts in on white background to react, ask "but wait...", "here's the
   thing", or to make a joke. Then we cut back to the world.
6. Rhythm: one shot per sentence or half-sentence (about 3-4 seconds). A longer pause and often a
   host shot close each idea block. Never stay on one image longer than ~8 seconds.
"""
