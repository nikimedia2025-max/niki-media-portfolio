#!/usr/bin/env python3
"""VIETLIFE placeholder art generator.

Generates TEMPORARY, clearly-flagged placeholder sprites so the Phase 1 prototype is playable.
These are NOT release art (see docs/ART_BIBLE.md). Everything is drawn procedurally with smooth,
anti-aliased shapes (supersampled), never pixel art. Re-running is deterministic.

Usage:  python3 tools/placeholder_art/generate_placeholders.py [--out client/assets/placeholder]
Writes PNGs plus client/assets/asset_manifest.json (placeholder: true on every entry).
"""
import argparse
import json
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

SS = 4  # supersampling factor
GENERATOR = "tools/placeholder_art/generate_placeholders.py"
VERSION = 1

# ---------------------------------------------------------------- helpers

def rgba(hex_or_tuple, a=255):
    if isinstance(hex_or_tuple, tuple):
        return hex_or_tuple if len(hex_or_tuple) == 4 else hex_or_tuple + (a,)
    h = hex_or_tuple.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


class Canvas:
    """Supersampled drawing surface working in final-pixel coordinates."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.img = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def _p(self, pts):
        return [(x * SS, y * SS) for x, y in pts]

    def ellipse(self, cx, cy, rx, ry, fill, outline=None, width=2.0):
        box = [(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS]
        self.d.ellipse(box, fill=rgba(fill) if fill else None,
                       outline=rgba(outline) if outline else None, width=int(width * SS) if outline else 0)

    def rect(self, x0, y0, x1, y1, fill, outline=None, width=2.0, radius=0):
        box = [x0 * SS, y0 * SS, x1 * SS, y1 * SS]
        self.d.rounded_rectangle(box, radius=radius * SS, fill=rgba(fill) if fill else None,
                                 outline=rgba(outline) if outline else None, width=int(width * SS) if outline else 0)

    def poly(self, pts, fill, outline=None, width=2.0):
        self.d.polygon(self._p(pts), fill=rgba(fill) if fill else None)
        if outline:
            p = self._p(pts)
            self.d.line(p + [p[0]], fill=rgba(outline), width=int(width * SS), joint="curve")

    def line(self, pts, color, width):
        self.d.line(self._p(pts), fill=rgba(color), width=int(width * SS), joint="curve")

    def capsule(self, a, b, r, fill, outline=None, ow=2.0):
        if outline:
            self._capsule(a, b, r + ow, outline)
        self._capsule(a, b, r, fill)

    def _capsule(self, a, b, r, color):
        self.d.line(self._p([a, b]), fill=rgba(color), width=int(2 * r * SS))
        for (x, y) in (a, b):
            self.d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=rgba(color))

    def result(self):
        return self.img.resize((self.w, self.h), Image.LANCZOS)


# ---------------------------------------------------------------- avatar

FRAME = 256
PIVOT = (128, 224)
DIRECTIONS = ["down", "left", "right", "up"]
ANIMS = {"idle": (0, 4), "walk": (4, 8)}  # start column, frame count
COLS = 12
OUTLINE = (58, 46, 46, 255)
NEUTRAL = (246, 246, 246, 255)      # tinted at runtime (dye / skin tone)
NEUTRAL_SHADE = (214, 214, 214, 255)


def avatar_pose(direction, anim, f):
    """Returns skeleton points for a frame in 256x256 space. 'left' is authored; 'right' mirrors it."""
    if anim == "idle":
        t = 2 * math.pi * f / 4
        bob = math.sin(t) * 1.2
        swing = 0.0
        lift_l = lift_r = 0.0
    else:
        t = 2 * math.pi * f / 8
        bob = -abs(math.sin(t)) * 3.0
        swing = math.sin(t)
        lift_l = max(0.0, math.sin(t)) * 5
        lift_r = max(0.0, -math.sin(t)) * 5
    p = {"bob": bob}
    if direction in ("down", "up"):
        p["head"] = (128, 84 + bob)
        p["torso"] = (107, 114 + bob, 149, 166 + bob)
        arm_dy = swing * 3
        p["arms"] = [((105, 121 + bob), (100 - abs(swing) * 2, 160 + bob - arm_dy)),
                     ((151, 121 + bob), (156 + abs(swing) * 2, 160 + bob + arm_dy))]
        p["legs"] = [((119, 166 + bob), (119, 216 - lift_l)), ((137, 166 + bob), (137, 216 - lift_r))]
        p["feet"] = [(119, 220 - lift_l, 0), (137, 220 - lift_r, 0)]
        p["front_arm"] = None
    else:
        p["head"] = (126, 84 + bob)
        p["torso"] = (114, 114 + bob, 142, 166 + bob)
        p["arms"] = [((128, 121 + bob), (128 - swing * 13, 159 + bob))]  # back arm
        p["front_arm"] = ((128, 121 + bob), (128 + swing * 13, 159 + bob))
        p["legs"] = [((128, 166 + bob), (128 - swing * 12, 216 - lift_r)),  # back leg
                     ((128, 166 + bob), (128 + swing * 12, 216 - lift_l))]  # front leg
        p["feet"] = [(128 - swing * 12 - 4, 220 - lift_r, -1), (128 + swing * 12 - 4, 220 - lift_l, -1)]
    return p


def draw_layer(layer, direction, anim, f):
    authored = "left" if direction == "right" else direction
    p = avatar_pose(authored, anim, f)
    c = Canvas(FRAME, FRAME)
    hx, hy = p["head"]
    tx0, ty0, tx1, ty1 = p["torso"]
    side = authored == "left"
    back = authored == "up"

    if layer == "shadow":
        c.ellipse(128, 222, 30, 8, (0, 0, 0, 70))

    elif layer == "body":  # skin: neck, arms, legs, head (tinted by skin tone)
        for a, b in p["arms"]:
            c.capsule(a, b, 6, NEUTRAL_SHADE if side else NEUTRAL, OUTLINE)
        for a, b in p["legs"]:
            c.capsule(a, b, 7, NEUTRAL, OUTLINE)
        c.rect(tx0, ty0, tx1, ty1, NEUTRAL, OUTLINE, radius=10)
        c.rect(hx - 6, hy + 18, hx + 6, ty0 + 4, NEUTRAL, OUTLINE)
        c.ellipse(hx, hy, 23, 25, NEUTRAL, OUTLINE, 2.2)
        if not back:
            if side:
                c.ellipse(hx - 22, hy + 3, 4, 6, NEUTRAL_SHADE, OUTLINE, 1.5)  # nose bump
            else:
                c.ellipse(hx - 23, hy + 3, 4, 6, NEUTRAL_SHADE, OUTLINE, 1.5)  # ears
                c.ellipse(hx + 23, hy + 3, 4, 6, NEUTRAL_SHADE, OUTLINE, 1.5)
        else:
            c.ellipse(hx - 23, hy + 3, 4, 6, NEUTRAL_SHADE, OUTLINE, 1.5)
            c.ellipse(hx + 23, hy + 3, 4, 6, NEUTRAL_SHADE, OUTLINE, 1.5)

    elif layer == "arm_front":  # side view front arm, drawn after the top
        if p["front_arm"]:
            a, b = p["front_arm"]
            c.capsule(a, b, 6, NEUTRAL, OUTLINE)

    elif layer == "face":  # not tinted
        if back:
            pass
        elif side:
            c.ellipse(hx - 12, hy + 2, 3.4, 4.6, "#2b2020")
            c.ellipse(hx - 13, hy + 0.5, 1.3, 1.6, "#ffffff")
            c.line([(hx - 18, hy - 8), (hx - 8, hy - 9)], "#4a3430", 2)
            c.line([(hx - 15, hy + 13), (hx - 9, hy + 14)], "#a0524a", 2)
            c.ellipse(hx - 6, hy + 9, 4, 2.5, (240, 140, 140, 110))
        else:
            for ex in (hx - 9, hx + 9):
                c.ellipse(ex, hy + 2, 3.6, 4.8, "#2b2020")
                c.ellipse(ex - 1, hy + 0.5, 1.4, 1.7, "#ffffff")
                c.line([(ex - 5, hy - 8), (ex + 5, hy - 8.5)], "#4a3430", 2)
            c.line([(hx - 5, hy + 13), (hx, hy + 15), (hx + 5, hy + 13)], "#a0524a", 2)
            c.ellipse(hx - 15, hy + 9, 4.5, 2.6, (240, 140, 140, 100))
            c.ellipse(hx + 15, hy + 9, 4.5, 2.6, (240, 140, 140, 100))

    elif layer in ("top_tshirt", "top_longsleeve"):
        long = layer == "top_longsleeve"
        for a, b in p["arms"]:
            end = b if long else (a[0] + (b[0] - a[0]) * 0.38, a[1] + (b[1] - a[1]) * 0.38)
            c.capsule(a, end, 8, NEUTRAL_SHADE, OUTLINE)
        c.rect(tx0 - 2, ty0 - 1, tx1 + 2, ty1 - 6, NEUTRAL, OUTLINE, radius=11)
        if not back and not side:
            c.poly([(hx - 7, ty0 - 1), (hx + 7, ty0 - 1), (hx, ty0 + 8)], NEUTRAL_SHADE, OUTLINE, 1.6)
        c.line([(tx0 + 2, ty1 - 10), (tx1 - 2, ty1 - 10)], NEUTRAL_SHADE, 2)

    elif layer in ("sleeve_tshirt", "sleeve_longsleeve"):
        if p["front_arm"]:
            a, b = p["front_arm"]
            long = layer == "sleeve_longsleeve"
            end = b if long else (a[0] + (b[0] - a[0]) * 0.38, a[1] + (b[1] - a[1]) * 0.38)
            c.capsule(a, end, 8, NEUTRAL, OUTLINE)

    elif layer in ("trousers_long", "trousers_shorts"):
        short = layer == "trousers_shorts"
        for a, b in p["legs"]:
            end = b if not short else (a[0] + (b[0] - a[0]) * 0.42, a[1] + (b[1] - a[1]) * 0.42)
            if not short:
                end = (end[0], end[1] - 4)
            c.capsule(a, end, 8.5, NEUTRAL, OUTLINE)
        c.rect(tx0 + 1, ty1 - 12, tx1 - 1, ty1 + 4, NEUTRAL, OUTLINE, radius=6)

    elif layer == "shoes":
        for fx, fy, d in p["feet"]:
            if d == 0:
                c.ellipse(fx, fy, 9, 5.5, NEUTRAL, OUTLINE, 1.8)
            else:
                c.ellipse(fx, fy, 11, 5.5, NEUTRAL, OUTLINE, 1.8)

    elif layer == "hair_short_front":
        if back:
            c.ellipse(hx, hy - 2, 25, 25, NEUTRAL, OUTLINE, 2)
            c.ellipse(hx, hy + 12, 20, 9, NEUTRAL_SHADE)
        elif side:
            c.poly([(hx - 22, hy - 4), (hx - 18, hy - 22), (hx, hy - 29), (hx + 20, hy - 22), (hx + 26, hy - 2),
                    (hx + 24, hy + 14), (hx + 8, hy + 8), (hx + 4, hy - 10), (hx - 12, hy - 12)], NEUTRAL, OUTLINE, 2)
        else:
            c.poly([(hx - 25, hy + 2), (hx - 22, hy - 18), (hx - 8, hy - 28), (hx + 10, hy - 28), (hx + 23, hy - 18),
                    (hx + 25, hy + 2), (hx + 18, hy - 8), (hx + 4, hy - 12), (hx - 6, hy - 8), (hx - 16, hy - 10)],
                   NEUTRAL, OUTLINE, 2)

    elif layer == "hair_long_front":
        if back:
            c.ellipse(hx, hy - 2, 26, 26, NEUTRAL, OUTLINE, 2)
        elif side:
            c.poly([(hx - 22, hy - 2), (hx - 18, hy - 22), (hx, hy - 30), (hx + 22, hy - 22), (hx + 27, hy + 2),
                    (hx + 25, hy + 18), (hx + 8, hy + 10), (hx + 2, hy - 10), (hx - 14, hy - 13)], NEUTRAL, OUTLINE, 2)
        else:
            c.poly([(hx - 26, hy + 14), (hx - 25, hy - 16), (hx - 8, hy - 29), (hx + 10, hy - 29), (hx + 25, hy - 16),
                    (hx + 26, hy + 14), (hx + 20, hy - 6), (hx + 2, hy - 14), (hx - 12, hy - 6), (hx - 20, hy - 4)],
                   NEUTRAL, OUTLINE, 2)

    elif layer == "hair_long_back":
        if back:
            c.rect(hx - 25, hy - 6, hx + 25, hy + 58, NEUTRAL_SHADE, OUTLINE, radius=16)
        elif side:
            c.rect(hx + 4, hy - 10, hx + 30, hy + 52, NEUTRAL_SHADE, OUTLINE, radius=14)
        else:
            c.rect(hx - 28, hy - 10, hx + 28, hy + 50, NEUTRAL_SHADE, OUTLINE, radius=16)

    elif layer == "hat_non_la":
        straw, shade = "#e9d39a", "#c9ae6c"
        top = hy - 50
        c.poly([(hx - 46, hy - 10), (hx, top), (hx + 46, hy - 10), (hx, hy - 3)], straw, "#8c7442", 2)
        c.line([(hx - 30, hy - 17), (hx + 30, hy - 17)], shade, 1.6)
        c.line([(hx - 16, hy - 30), (hx + 16, hy - 30)], shade, 1.4)
        if not back:
            c.line([(hx - 18, hy - 8), (hx - 14, hy + 20)], "#b23a3a", 1.4)
            c.line([(hx + 18, hy - 8), (hx + 14, hy + 20)], "#b23a3a", 1.4)

    img = c.result()
    if direction == "right":
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    return img


AVATAR_LAYERS = {
    # asset_id: (generator layer name, tint default, layer slot)
    "avatar.shadow": ("shadow", None, "shadow"),
    "avatar.body_base": ("body", "skin", "body"),
    "avatar.body_arm_front": ("arm_front", "skin", "arm_front"),
    "avatar.face_basic": ("face", None, "face"),
    "avatar.hair_short_front": ("hair_short_front", "dye", "front_hair"),
    "avatar.hair_long_front": ("hair_long_front", "dye", "front_hair"),
    "avatar.hair_long_back": ("hair_long_back", "dye", "rear_hair"),
    "avatar.top_tshirt": ("top_tshirt", "dye", "top"),
    "avatar.top_tshirt_sleeve": ("sleeve_tshirt", "dye", "sleeve_front"),
    "avatar.top_longsleeve": ("top_longsleeve", "dye", "top"),
    "avatar.top_longsleeve_sleeve": ("sleeve_longsleeve", "dye", "sleeve_front"),
    "avatar.trousers_long": ("trousers_long", "dye", "trousers"),
    "avatar.trousers_shorts": ("trousers_shorts", "dye", "trousers"),
    "avatar.shoes_basic": ("shoes", "dye", "shoes"),
    "avatar.hat_non_la": ("hat_non_la", None, "hat"),
}


def build_avatar(out_dir, manifest):
    os.makedirs(os.path.join(out_dir, "avatar"), exist_ok=True)
    for asset_id, (layer, tint, slot) in AVATAR_LAYERS.items():
        sheet = Image.new("RGBA", (FRAME * COLS, FRAME * len(DIRECTIONS)), (0, 0, 0, 0))
        for row, d in enumerate(DIRECTIONS):
            for anim, (start, count) in ANIMS.items():
                for f in range(count):
                    sheet.paste(draw_layer(layer, d, anim, f), ((start + f) * FRAME, row * FRAME))
        rel = f"avatar/{asset_id.split('.', 1)[1]}.png"
        sheet.save(os.path.join(out_dir, rel), optimize=True)
        manifest.append({
            "id": asset_id, "path": rel, "kind": "avatar_layer_sheet", "slot": slot, "tint": tint,
            "width": sheet.width, "height": sheet.height, "frame_size": [FRAME, FRAME], "anchor": list(PIVOT),
            "directions": DIRECTIONS, "hframes": COLS, "vframes": len(DIRECTIONS),
            "animations": {k: {"start": v[0], "frames": v[1], "fps": 6 if k == "idle" else 10} for k, v in ANIMS.items()},
        })


# ---------------------------------------------------------------- environment

def noise_tile(size, base, var, seed, specks=None, blades=False):
    rnd = random.Random(seed)
    img = Image.new("RGBA", (size, size), rgba(base))
    px = img.load()
    for y in range(size):
        for x in range(size):
            n = (math.sin(x * 0.19 + seed) + math.sin(y * 0.23 + seed * 2) + math.sin((x + y) * 0.11)) / 3
            r, g, b, a = px[x, y]
            k = n * var + rnd.uniform(-var / 3, var / 3)
            px[x, y] = (max(0, min(255, int(r + k))), max(0, min(255, int(g + k))), max(0, min(255, int(b + k))), 255)
    d = ImageDraw.Draw(img)
    if specks:
        for _ in range(specks[0]):
            x, y = rnd.randrange(size), rnd.randrange(size)
            rr = rnd.uniform(1, specks[2])
            for ox in (-size, 0, size):
                for oy in (-size, 0, size):
                    d.ellipse([x + ox - rr, y + oy - rr, x + ox + rr, y + oy + rr], fill=rgba(specks[1], 160))
    if blades:
        for _ in range(70):
            x, y = rnd.randrange(size), rnd.randrange(size)
            col = rgba(blades, 150)
            for ox in (-size, 0, size):
                for oy in (-size, 0, size):
                    d.line([(x + ox, y + oy), (x + ox + rnd.uniform(-2, 2), y + oy - rnd.uniform(4, 8))], fill=col, width=1)
    return img.filter(ImageFilter.SMOOTH)


def build_ground(out_dir, manifest):
    os.makedirs(os.path.join(out_dir, "ground"), exist_ok=True)
    S = 128
    tiles = {}
    tiles["grass"] = noise_tile(S, "#7fb35a", 14, 1, specks=(26, "#a6cf72", 2.2), blades="#5b8f3e")
    tiles["dirt"] = noise_tile(S, "#c9a575", 12, 2, specks=(40, "#a7845a", 1.8))
    tiles["paddy"] = noise_tile(S, "#86b8a0", 10, 3)
    d = ImageDraw.Draw(tiles["paddy"])
    for row in range(0, S, 16):
        for col in range(4, S, 12):
            x, y = col + (row // 16 % 2) * 6, row + 8
            d.line([(x, y + 6), (x - 3, y - 5)], fill=rgba("#4f8f3a"), width=2)
            d.line([(x, y + 6), (x + 3, y - 5)], fill=rgba("#5ea347"), width=2)
            d.line([(x, y + 6), (x, y - 7)], fill=rgba("#6cb553"), width=2)
    tiles["water"] = noise_tile(S, "#4f9bc7", 10, 4)
    d = ImageDraw.Draw(tiles["water"])
    rnd = random.Random(9)
    for _ in range(14):
        x, y = rnd.randrange(S), rnd.randrange(S)
        for ox in (-S, 0, S):
            d.arc([x + ox - 10, y - 3, x + ox + 10, y + 3], 200, 340, fill=rgba("#d8eef7", 170), width=2)
    tiles["sidewalk"] = noise_tile(S, "#e6dcc8", 6, 5)
    d = ImageDraw.Draw(tiles["sidewalk"])
    for i in range(0, S + 1, 32):
        d.line([(i, 0), (i, S)], fill=rgba("#c9bca3"), width=2)
        d.line([(0, i), (S, i)], fill=rgba("#c9bca3"), width=2)
    tiles["asphalt"] = noise_tile(S, "#5b6066", 8, 6, specks=(60, "#6f757b", 1.2))
    tiles["plaza"] = noise_tile(S, "#d8c3a3", 7, 7)
    d = ImageDraw.Draw(tiles["plaza"])
    for i in range(0, S + 1, 64):
        d.line([(i, 0), (i, S)], fill=rgba("#bfa682"), width=2)
        d.line([(0, i), (S, i)], fill=rgba("#bfa682"), width=2)
    for name, img in tiles.items():
        rel = f"ground/{name}.png"
        img.save(os.path.join(out_dir, rel), optimize=True)
        manifest.append({"id": f"ground.{name}", "path": rel, "kind": "ground_tile", "width": S, "height": S,
                         "anchor": [0, 0], "repeat": True, "world_size": [S, S]})


def prop_image(name):
    """Returns (image, anchor) for an environment prop. Anchor = foot point (bottom-centre) for objects,
    centre for ground decals."""
    if name == "tree_round":
        c = Canvas(170, 220)
        c.ellipse(85, 208, 40, 10, (0, 0, 0, 60))
        c.rect(76, 130, 94, 210, "#7a5233", "#4a321f", radius=6)
        for (x, y, r, col) in [(55, 110, 42, "#4f8f3a"), (115, 108, 44, "#4a8a36"), (85, 70, 52, "#5aa043"),
                               (60, 80, 34, "#62a94a"), (112, 76, 36, "#5ba245")]:
            c.ellipse(x, y, r, r * 0.92, col, "#355f27", 2.2)
        for (x, y, r) in [(72, 55, 12), (98, 60, 9), (58, 95, 8)]:
            c.ellipse(x, y, r, r * 0.8, (190, 230, 150, 120))
        return c.result(), (85, 208)
    if name == "tree_palm":
        c = Canvas(150, 240)
        c.ellipse(75, 230, 34, 9, (0, 0, 0, 60))
        c.line([(75, 230), (72, 170), (78, 110), (74, 70)], "#8b6a43", 13)
        for i in range(6):
            y = 220 - i * 26
            c.line([(66, y), (84, y - 4)], "#6d5232", 2)
        for ang in [200, 235, 270, 305, 340, 20]:
            a = math.radians(ang)
            ex, ey = 74 + math.cos(a) * 66, 66 + math.sin(a) * 40 + 18
            c.line([(74, 66), ((74 + ex) / 2, min(66, ey) - 18), (ex, ey)], "#3f8a3a", 11)
        c.ellipse(74, 68, 10, 9, "#5b3f22")
        return c.result(), (75, 230)
    if name == "bush":
        c = Canvas(90, 64)
        c.ellipse(45, 58, 36, 7, (0, 0, 0, 55))
        for (x, y, r) in [(28, 38, 20), (60, 38, 20), (45, 27, 22)]:
            c.ellipse(x, y, r, r * 0.86, "#4f9a44", "#2f6328", 2)
        c.ellipse(36, 22, 7, 5, (200, 240, 160, 120))
        return c.result(), (45, 58)
    if name == "flowers":
        c = Canvas(70, 40)
        rnd = random.Random(3)
        for _ in range(9):
            x, y = rnd.uniform(8, 62), rnd.uniform(8, 32)
            col = rnd.choice(["#f2c14e", "#e86a6a", "#ffffff", "#c77dd6"])
            c.ellipse(x, y, 4, 4, col, "#7a5a3a", 1)
            c.ellipse(x, y, 1.5, 1.5, "#7a5a2a")
        return c.result(), (35, 20)
    if name == "house_cap4":
        c = Canvas(320, 300)
        c.ellipse(160, 290, 150, 14, (0, 0, 0, 60))
        c.rect(30, 140, 290, 288, "#efe3c4", "#7a6248", radius=4)            # walls
        c.rect(30, 270, 290, 288, "#d7c39a", "#7a6248", radius=2)            # plinth
        c.poly([(10, 150), (60, 60), (260, 60), (310, 150)], "#c4553b", "#6e2a1c", 3)  # tile roof
        for i in range(8):
            y = 70 + i * 10
            c.line([(60 - (y - 60) * 0.55, y), (260 + (y - 60) * 0.55, y)], "#a8432d", 2)
        c.rect(40, 150, 280, 160, "#8e6a46", None)                           # eave beam
        c.rect(135, 190, 185, 286, "#8a5a36", "#4e321d", radius=3)           # door
        c.ellipse(176, 240, 3, 3, "#e8c86a")
        for wx in (60, 225):
            c.rect(wx, 186, wx + 40, 232, "#9ec9d9", "#5a4630", radius=3)
            c.line([(wx + 20, 186), (wx + 20, 232)], "#5a4630", 2)
        for px_ in (34, 286):
            c.rect(px_ - 5, 156, px_ + 5, 288, "#9c7a54", "#5a4630")
        return c.result(), (160, 288)
    if name == "tea_stall":
        c = Canvas(220, 200)
        c.ellipse(110, 190, 100, 10, (0, 0, 0, 55))
        c.rect(30, 70, 38, 188, "#8b6a43", None)
        c.rect(182, 70, 190, 188, "#8b6a43", None)
        c.poly([(14, 80), (110, 30), (206, 80)], "#3f8f6a", "#245a42", 3)
        for i, x in enumerate(range(24, 200, 24)):
            c.poly([(x, 80), (x + 12, 92), (x + 24, 80)], "#f4efe0" if i % 2 else "#3f8f6a", "#245a42", 1.4)
        c.rect(40, 130, 180, 186, "#b4875a", "#6b4a2c", radius=4)
        c.rect(40, 124, 180, 134, "#d4a877", "#6b4a2c", radius=3)
        for x in (70, 100, 130, 152):
            c.rect(x, 108, x + 12, 124, "#f3f3f3", "#6b6b6b", radius=2)
            c.rect(x + 2, 110, x + 10, 116, "#b8632f")
        c.ellipse(62, 98, 14, 4, "#5a7f4a")
        return c.result(), (110, 188)
    if name == "market_stall":
        c = Canvas(200, 190)
        c.ellipse(100, 180, 92, 10, (0, 0, 0, 55))
        c.rect(24, 62, 31, 178, "#8b6a43", None)
        c.rect(169, 62, 176, 178, "#8b6a43", None)
        for i in range(8):
            x0 = 12 + i * 22
            c.poly([(x0, 70), (x0 + 22, 70), (x0 + 22 - 6, 38), (x0 + 6 - 6, 38)], "#e05b4a" if i % 2 == 0 else "#f6eddc", "#7a3a2c", 1.2)
        c.rect(30, 120, 170, 176, "#a27b52", "#5e4129", radius=4)
        c.rect(30, 112, 170, 124, "#c99b6a", "#5e4129", radius=3)
        rnd = random.Random(5)
        for i in range(10):
            x = 44 + i * 13
            c.ellipse(x, 104, 8, 8, rnd.choice(["#f2a33a", "#7fb53c", "#d64a3a", "#f4d04a"]), "#5e4129", 1.2)
        return c.result(), (100, 178)
    if name == "bus_stop":
        c = Canvas(140, 170)
        c.ellipse(70, 162, 60, 8, (0, 0, 0, 55))
        c.rect(16, 50, 22, 162, "#6c7a86", None)
        c.rect(118, 50, 124, 162, "#6c7a86", None)
        c.rect(8, 38, 132, 54, "#2f6f8f", "#1f4a5f", radius=4)
        c.rect(22, 110, 118, 122, "#b98b55", "#6b4a2c", radius=3)
        c.rect(26, 122, 32, 150, "#6b4a2c", None)
        c.rect(108, 122, 114, 150, "#6b4a2c", None)
        c.rect(52, 6, 88, 34, "#f3c13a", "#7a5a12", radius=6)
        c.rect(66, 34, 74, 40, "#6c7a86", None)
        c.poly([(60, 26), (64, 12), (76, 12), (80, 26)], "#2f6f8f")
        return c.result(), (70, 162)
    if name == "bench":
        c = Canvas(110, 70)
        c.ellipse(55, 64, 48, 6, (0, 0, 0, 50))
        c.rect(10, 18, 100, 30, "#a8784a", "#5e4129", radius=3)
        c.rect(10, 34, 100, 46, "#b98b55", "#5e4129", radius=3)
        for x in (16, 88):
            c.rect(x, 46, x + 6, 64, "#4d5559", None)
        return c.result(), (55, 64)
    if name == "street_lamp":
        c = Canvas(40, 170)
        c.ellipse(20, 164, 14, 4, (0, 0, 0, 55))
        c.rect(17, 28, 23, 164, "#3d4a52", None)
        c.rect(12, 156, 28, 166, "#3d4a52", None, radius=2)
        c.rect(8, 14, 32, 30, "#2c363c", None, radius=6)
        c.ellipse(20, 26, 9, 5, "#ffe6a3")
        return c.result(), (20, 164)
    if name == "haystack":
        c = Canvas(100, 80)
        c.ellipse(50, 74, 44, 7, (0, 0, 0, 55))
        c.poly([(8, 72), (20, 30), (50, 10), (80, 30), (92, 72)], "#e3c062", "#8e7230", 2.2)
        for i in range(7):
            c.line([(18 + i * 11, 70), (28 + i * 6, 26)], "#c7a245", 1.6)
        return c.result(), (50, 72)
    if name == "fountain":
        c = Canvas(220, 160)
        c.ellipse(110, 150, 104, 12, (0, 0, 0, 50))
        c.ellipse(110, 118, 100, 34, "#c9c2b5", "#7d776c", 3)
        c.ellipse(110, 112, 86, 26, "#5ea9d4", "#3f7fa6", 2)
        c.rect(98, 50, 122, 112, "#d8d2c6", "#7d776c", radius=6)
        c.ellipse(110, 52, 30, 10, "#c9c2b5", "#7d776c", 2)
        c.line([(110, 46), (110, 18)], "#bfe4f5", 6)
        for dx in (-26, 26):
            c.line([(110, 30), (110 + dx * 0.6, 22), (110 + dx, 44)], "#bfe4f5", 4)
        return c.result(), (110, 150)
    if name in ("fashion_shop", "cafe", "job_center"):
        c = Canvas(400, 340)
        wall, trim, awn1, awn2, sign = {
            "fashion_shop": ("#f4ece6", "#b98aa0", "#d65a8a", "#fbe3ec", "#8a3d5e"),
            "cafe": ("#f1e6d3", "#7b5a3c", "#5b3b2a", "#e9d6b8", "#3e2a1f"),
            "job_center": ("#e7ecef", "#5a6f80", "#3c5a8a", "#dfe8f2", "#24364f"),
        }[name]
        c.ellipse(200, 334, 196, 10, (0, 0, 0, 55))
        c.rect(14, 70, 386, 332, wall, "#6f6a62", radius=4)
        c.rect(6, 58, 394, 82, trim, "#4f4a44", radius=4)
        c.rect(120, 22, 280, 64, sign, "#1e1b18", radius=10)
        c.rect(134, 34, 266, 52, (255, 255, 255, 230), None, radius=6)
        for x in (40, 290):
            c.rect(x, 100, x + 70, 160, "#a9d4e4", "#5a6f80", radius=4)
        for i in range(12):
            x0 = 14 + i * 31
            c.poly([(x0, 190), (x0 + 31, 190), (x0 + 31, 214), (x0 + 15, 224), (x0, 214)], awn1 if i % 2 == 0 else awn2, "#4f4a44", 1.2)
        c.rect(36, 230, 160, 318, "#b7dcea", "#5a6f80", radius=4)
        c.rect(240, 230, 364, 318, "#b7dcea", "#5a6f80", radius=4)
        c.rect(170, 226, 230, 332, "#7b5a3c", "#3e2a1f", radius=3)
        c.ellipse(221, 284, 3, 3, "#e8c86a")
        if name == "fashion_shop":
            for x in (70, 120, 270, 320):
                c.ellipse(x, 252, 10, 10, "#f0c9a8", "#6b4a2c", 1.4)
                c.poly([(x - 16, 314), (x - 12, 266), (x + 12, 266), (x + 16, 314)], ["#d65a8a", "#3f8f6a", "#e0a526", "#3c5a8a"][(x // 50) % 4], "#4f4a44", 1.4)
        elif name == "cafe":
            for x in (60, 110, 270, 320):
                c.rect(x - 14, 290, x + 14, 296, "#5b3b2a", None, radius=2)
                c.rect(x - 6, 276, x + 6, 290, "#ffffff", "#5b3b2a", 1.2, radius=2)
        else:
            for x in (98, 302):
                c.rect(x - 40, 250, x + 40, 300, "#f6f1e3", "#5a6f80", 1.4, radius=3)
                for k in range(3):
                    c.line([(x - 30, 262 + k * 12), (x + 30, 262 + k * 12)], "#9aa7b3", 2)
        return c.result(), (200, 332)
    if name == "apartment_block":
        c = Canvas(330, 420)
        c.ellipse(165, 412, 160, 10, (0, 0, 0, 55))
        c.rect(16, 40, 314, 412, "#e9e0cf", "#6f6a62", radius=4)
        c.rect(8, 28, 322, 48, "#8b9aa6", "#4f5a62", radius=4)
        for row in range(5):
            for col in range(4):
                x, y = 34 + col * 72, 62 + row * 62
                c.rect(x, y, x + 50, y + 40, "#a9d4e4", "#5a6f80", radius=3)
                c.rect(x - 4, y + 40, x + 54, y + 46, "#b9b1a2", "#6f6a62", 1, radius=2)
                if (row + col) % 3 == 0:
                    c.ellipse(x + 10, y + 38, 8, 5, "#5aa043")
        c.rect(135, 356, 195, 412, "#7b5a3c", "#3e2a1f", radius=3)
        return c.result(), (165, 412)
    if name == "farm_plot":
        c = Canvas(104, 70)
        c.rect(4, 6, 100, 64, "#8a5f3b", "#5b3c22", 2.5, radius=8)
        for i in range(4):
            y = 16 + i * 12
            c.line([(12, y), (92, y)], "#6e4a2c", 4)
            c.line([(12, y + 3), (92, y + 3)], "#a77a52", 2)
        return c.result(), (52, 35)
    if name == "dock":
        c = Canvas(232, 72)
        c.rect(4, 6, 228, 66, "#a8794c", "#5e4129", 2.5, radius=4)
        for x in range(16, 228, 22):
            c.line([(x, 8), (x, 64)], "#7e5733", 2)
        for x in (10, 120, 222):
            c.ellipse(x, 66, 6, 4, "#5e4129")
        return c.result(), (116, 36)
    if name == "crosswalk":
        c = Canvas(110, 256)
        for i in range(7):
            y = 14 + i * 34
            c.rect(10, y, 100, y + 20, (240, 240, 236, 230), None, radius=3)
        return c.result(), (55, 128)
    raise KeyError(name)


PROP_ASSETS = {
    "env.common.tree_round": "tree_round", "env.common.tree_palm": "tree_palm", "env.common.bush": "bush",
    "env.common.flowers": "flowers", "env.common.bench": "bench", "env.common.bus_stop": "bus_stop",
    "env.rural.house_cap4": "house_cap4", "env.rural.tea_stall": "tea_stall", "env.rural.market_stall": "market_stall",
    "env.rural.haystack": "haystack", "env.rural.farm_plot": "farm_plot", "env.rural.dock": "dock",
    "env.city.street_lamp": "street_lamp", "env.city.fountain": "fountain", "env.city.fashion_shop": "fashion_shop",
    "env.city.cafe": "cafe", "env.city.job_center": "job_center", "env.city.apartment_block": "apartment_block",
    "env.city.crosswalk": "crosswalk",
}


def build_props(out_dir, manifest):
    os.makedirs(os.path.join(out_dir, "env"), exist_ok=True)
    for asset_id, name in PROP_ASSETS.items():
        img, anchor = prop_image(name)
        rel = f"env/{name}.png"
        img.save(os.path.join(out_dir, rel), optimize=True)
        manifest.append({"id": asset_id, "path": rel, "kind": "prop", "width": img.width, "height": img.height,
                         "anchor": list(anchor)})


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.abspath(os.path.join(here, "..", ".."))
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(root, "client", "assets", "placeholder"))
    ap.add_argument("--manifest", default=os.path.join(root, "client", "assets", "asset_manifest.json"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    entries = []
    build_ground(args.out, entries)
    build_props(args.out, entries)
    build_avatar(args.out, entries)
    base = os.path.relpath(args.out, os.path.join(root, "client"))
    for e in entries:
        e["path"] = "res://" + "/".join([base.replace(os.sep, "/"), e["path"]])
        e.update({"license": "Project-generated placeholder (no third-party content)", "source": GENERATOR,
                  "version": VERSION, "placeholder": True})
    doc = {"kind": "asset_manifest", "schema_version": 1,
           "notes": "Every entry flagged placeholder=true is TEMPORARY functional art and must be replaced by approved HD cartoon art before release.",
           "entries": entries}
    with open(args.manifest, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"wrote {len(entries)} placeholder assets -> {args.out}")


if __name__ == "__main__":
    main()
