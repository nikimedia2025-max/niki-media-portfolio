"""Layered avatar renderer (placeholder art, version 2).

Smooth cartoon style: tapered limbs, cel-shade band on the side away from the light (top-left), coloured
outlines, big eyes with catch-lights, hair with sheen. Tinted layers are drawn in grey levels that the client
shader maps onto the dye / skin colour:  OUT (outline) < SHADE < BASE  and  HI (sheen, lerps toward white).
'right' is the mirror of 'left'. Each layer is a 12x4 sheet of 256x256 frames, foot pivot (128, 224).
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

FRAME = 256
SS = 3                     # supersampling
W = FRAME * SS
PIVOT = (128, 224)
DIRECTIONS = ["down", "left", "right", "up"]
ANIMS = {"idle": (0, 4), "walk": (4, 8)}  # start column, frame count
COLS = 12

# grey levels for tinted layers (client shader: v <= BASE -> tint * v / BASE, v > BASE -> toward white)
BASE, SHADE, DEEP, OUT, HI = 232, 186, 160, 74, 255
BASE_LEVEL = BASE / 255.0


def g(v, a=255):
    return (v, v, v, a)


def hexc(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


# ---------------------------------------------------------------- masks

class Mask:
    """L-mode mask in supersampled space; coordinates in frame pixels."""

    def __init__(self):
        self.im = Image.new("L", (W, W), 0)
        self.d = ImageDraw.Draw(self.im)

    def ell(self, cx, cy, rx, ry, v=255):
        self.d.ellipse([(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS], fill=v)
        return self

    def poly(self, pts, v=255):
        self.d.polygon([(x * SS, y * SS) for x, y in pts], fill=v)
        return self

    def rrect(self, x0, y0, x1, y1, r, v=255):
        self.d.rounded_rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], radius=r * SS, fill=v)
        return self

    def line(self, pts, w, v=255):
        self.d.line([(x * SS, y * SS) for x, y in pts], fill=v, width=max(1, int(w * SS)), joint="curve")
        for x, y in (pts[0], pts[-1]):
            r = w / 2
            self.d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=v)
        return self

    def limb(self, pts, radii, v=255):
        """Tapered capsule chain through pts with a radius per point."""
        for (x, y), r in zip(pts, radii):
            self.ell(x, y, r, r, v)
        for (a, ra), (b, rb) in zip(zip(pts, radii), zip(pts[1:], radii[1:])):
            dx, dy = b[0] - a[0], b[1] - a[1]
            n = math.hypot(dx, dy) or 1.0
            px, py = -dy / n, dx / n
            self.poly([(a[0] + px * ra, a[1] + py * ra), (b[0] + px * rb, b[1] + py * rb),
                       (b[0] - px * rb, b[1] - py * rb), (a[0] - px * ra, a[1] - py * ra)], v)
        return self

    def arr(self):
        return np.asarray(self.im)


def _shift(a, dx, dy):
    """out[y, x] = a[y + dy, x + dx] (zero outside)."""
    out = np.zeros_like(a)
    h, w = a.shape
    ys, yd = (slice(dy, h), slice(0, h - dy)) if dy >= 0 else (slice(0, h + dy), slice(-dy, h))
    xs, xd = (slice(dx, w), slice(0, w - dx)) if dx >= 0 else (slice(0, w + dx), slice(-dx, w))
    out[yd, xd] = a[ys, xs]
    return out


def _solid(size, color):
    return Image.new("RGBA", size, color)


class Layer:
    def __init__(self):
        self.img = Image.new("RGBA", (W, W), (0, 0, 0, 0))

    def paint(self, m, fill, shade=None, outline=g(OUT), ow=2.0, band=4.0, clip=None, soft=0.0):
        """Fill mask m; optional cel shade band toward bottom-right and an outline ring underneath."""
        im = m.im if isinstance(m, Mask) else m
        if clip is not None:
            im = Image.fromarray(np.minimum(np.asarray(im), clip.arr()))
        bbox = im.getbbox()
        if not bbox:
            return
        pad = int((ow + band + 3) * SS)
        box = (max(0, bbox[0] - pad), max(0, bbox[1] - pad), min(W, bbox[2] + pad), min(W, bbox[3] + pad))
        mc = im.crop(box)
        if soft:
            mc = mc.filter(ImageFilter.GaussianBlur(soft * SS))
        out = Image.new("RGBA", mc.size, (0, 0, 0, 0))
        if outline is not None and ow > 0:
            grown = mc.filter(ImageFilter.GaussianBlur(ow * SS * 0.55)).point(lambda v: 0 if v < 6 else min(255, (v - 6) * 10))
            out.paste(_solid(mc.size, outline), (0, 0), grown)
        out.paste(_solid(mc.size, fill), (0, 0), mc)
        if shade is not None and band > 0:
            a = np.asarray(mc).astype(np.int16)
            d = int(band * SS)
            moved = _shift(a, int(d * 0.55), d)
            b = np.clip(np.minimum(a, 255 - moved), 0, 255).astype(np.uint8)
            bm = Image.fromarray(b).filter(ImageFilter.GaussianBlur(0.5 * SS))
            bm = Image.fromarray(np.minimum(np.asarray(bm), np.asarray(mc)))
            out.paste(_solid(mc.size, shade), (0, 0), bm)
        self.img.alpha_composite(out, dest=box[:2])

    def gloss(self, m, color, clip, blur=0.6):
        """Highlight shape clipped to another mask, no outline."""
        a = np.minimum(m.arr(), clip.arr())
        im = Image.fromarray(a).filter(ImageFilter.GaussianBlur(blur * SS))
        self.img.alpha_composite(Image.composite(_solid((W, W), color), Image.new("RGBA", (W, W), (0, 0, 0, 0)), im))

    def stroke(self, pts, w, color):
        m = Mask().line(pts, w)
        self.img.alpha_composite(Image.composite(_solid((W, W), color), Image.new("RGBA", (W, W), (0, 0, 0, 0)), m.im))

    def result(self):
        return self.img.resize((FRAME, FRAME), Image.LANCZOS)


# ---------------------------------------------------------------- pose

def pose(view, anim, f):
    """view: front | back | side (side faces left). Returns joint positions in frame pixels."""
    if anim == "idle":
        t = 2 * math.pi * f / 4
        bob, swing, lift = math.sin(t) * 1.0, 0.0, (0.0, 0.0)
    else:
        t = 2 * math.pi * f / 8
        bob = -abs(math.sin(t)) * 3.0
        swing = math.sin(t)
        lift = (max(0.0, math.sin(t)) * 6.0, max(0.0, -math.sin(t)) * 6.0)
    p = {"view": view, "bob": bob, "swing": swing}
    sy = 108 + bob
    p["sy"] = sy
    if view in ("front", "back"):
        hx, hy = 128, 70 + bob
        p["head"] = (hx, hy)
        p["torso"] = [(110, sy), (146, sy), (143.5, sy + 26), (145, sy + 45), (111, sy + 45), (112.5, sy + 26)]
        p["pelvis"] = [(111, sy + 36), (145, sy + 36), (146, sy + 50), (110, sy + 50)]
        legs = []
        for i, x in enumerate((119.5, 136.5)):
            lf = lift[i]
            hip = (x, 152 + bob)
            ankle = (x + (-0.5 if i == 0 else 0.5), 207 - lf)
            knee = (x + (-0.6 if i == 0 else 0.6), (hip[1] + ankle[1]) / 2)
            legs.append({"pts": [hip, knee, ankle], "foot": (ankle[0], 212 - lf), "back": False})
        p["legs"] = legs
        arms = []
        for i, side in enumerate((-1, 1)):
            s = swing * (1 if i == 0 else -1)
            sh = (128 + side * 19.5, sy + 6)
            el = (128 + side * (22.5 + abs(s) * 0.8), sy + 26 - s * 1.5)
            wr = (128 + side * (23.5 + abs(s)), sy + 44 - s * 4.5)
            arms.append({"pts": [sh, el, wr], "hand": (wr[0], wr[1] + 4)})
        p["arms_back"], p["arm_front"] = arms, None
    else:
        hx, hy = 126, 70 + bob
        p["head"] = (hx, hy)
        p["torso"] = [(116, sy), (139, sy + 1), (141, sy + 26), (141.5, sy + 45), (115, sy + 45), (114, sy + 28),
                      (112.5, sy + 12)]
        p["pelvis"] = [(115, sy + 36), (141.5, sy + 36), (142, sy + 50), (114.5, sy + 50)]
        legs = []
        for i, s in enumerate((-1, 1)):  # 0 = back leg, 1 = front leg
            a = swing * s
            lf = lift[i]
            hip = (128.5, 152 + bob)
            ankle = (hip[0] - a * 16, 207 - lf)
            knee = ((hip[0] + ankle[0]) / 2 - (2.5 + lf * 1.3), (hip[1] + ankle[1]) / 2)
            legs.append({"pts": [hip, knee, ankle], "foot": (ankle[0], 212 - lf), "back": i == 0})
        p["legs"] = legs

        def arm(c):
            sh = (128, sy + 6)
            el = (sh[0] - math.sin(c) * 20, sh[1] + math.cos(c) * 20)
            c2 = c + 0.3
            wr = (el[0] - math.sin(c2) * 18, el[1] + math.cos(c2) * 18)
            return {"pts": [sh, el, wr], "hand": (wr[0] - math.sin(c2) * 3.5, wr[1] + math.cos(c2) * 3.5)}

        p["arms_back"] = [arm(swing * 0.5)]
        p["arm_front"] = arm(-swing * 0.5)
    return p


LIMB_R = {"arm": (6.4, 5.4, 4.6), "leg": (8.6, 7.2, 5.8)}


def arm_mask(arm, sleeve=None, grow=0.0):
    pts = arm["pts"]
    r = [x + grow for x in LIMB_R["arm"]]
    m = Mask()
    if sleeve is None:
        m.limb(pts, r)
        m.ell(arm["hand"][0], arm["hand"][1], 5.4, 5.8)
    elif sleeve == "short":
        e = pts[1]
        mid = (pts[0][0] + (e[0] - pts[0][0]) * 0.72, pts[0][1] + (e[1] - pts[0][1]) * 0.72)
        m.limb([pts[0], mid], [r[0] + 1.4, r[1] + 2.2])
    else:
        m.limb(pts, [r[0] + 1.2, r[1] + 1.2, r[2] + 1.6])
    return m


def leg_mask(leg, kind=None):
    pts = leg["pts"]
    r = LIMB_R["leg"]
    m = Mask()
    if kind is None:
        m.limb(pts, r)
    elif kind == "long":
        a = pts[2]
        end = (a[0], a[1] - 2)
        m.limb([pts[0], pts[1], end], [r[0] + 1.8, r[1] + 1.9, r[2] + 2.6])
    else:  # shorts
        k = pts[1]
        end = (pts[0][0] + (k[0] - pts[0][0]) * 0.78, pts[0][1] + (k[1] - pts[0][1]) * 0.78)
        m.limb([pts[0], end], [r[0] + 2.2, r[0] + 2.6])
    return m


# ---------------------------------------------------------------- layers

def head_mask(p):
    hx, hy = p["head"]
    m = Mask()
    if p["view"] == "side":
        m.ell(hx, hy - 1, 23, 26).ell(hx - 2, hy + 9, 20, 18)
    else:
        m.ell(hx, hy - 1, 25, 26).ell(hx, hy + 9, 21.5, 18)
    return m


def draw_body(L, p, front_arm_only=False):
    skin_out = g(96)
    if front_arm_only:
        if p["arm_front"]:
            L.paint(arm_mask(p["arm_front"]), g(BASE), g(SHADE), skin_out, band=3)
        return
    hx, hy = p["head"]
    side = p["view"] == "side"
    for arm in p["arms_back"]:
        L.paint(arm_mask(arm), g(SHADE if side else BASE), g(DEEP if side else SHADE), skin_out, band=3)
    for leg in sorted(p["legs"], key=lambda l: not l["back"]):
        L.paint(leg_mask(leg), g(SHADE if leg["back"] else BASE), g(DEEP if leg["back"] else SHADE), skin_out, band=3)
    L.paint(Mask().poly(p["torso"]), g(BASE), g(SHADE), skin_out, band=5)
    nx = hx + (2 if side else 0)
    L.paint(Mask().rrect(nx - 6.5, hy + 18, nx + 6.5, p["sy"] + 6, 4), g(SHADE), g(DEEP), skin_out, band=2)
    if side:
        L.paint(Mask().ell(hx + 6, hy + 4, 4.5, 6), g(BASE), g(SHADE), skin_out, band=2)   # ear
    else:
        for ex in (hx - 24.5, hx + 24.5):
            L.paint(Mask().ell(ex, hy + 4, 4.2, 6), g(BASE), g(SHADE), skin_out, band=2)
    L.paint(head_mask(p), g(BASE), g(SHADE), skin_out, ow=2.2, band=5)
    if side:
        L.paint(Mask().ell(hx - 22, hy + 11, 3.2, 3.6), g(BASE), None, None)  # nose tip on the profile
        L.stroke([(hx - 23.5, hy + 7), (hx - 25, hy + 12), (hx - 22, hy + 14)], 1.0, g(OUT + 40, 200))


def draw_face(L, p):
    view = p["view"]
    if view == "back":
        return
    hx, hy = p["head"]
    iris, pupil, lash = hexc("#5a3626"), hexc("#20140f"), hexc("#2a1a15")
    brow, mouth, blush = hexc("#5a3a2e", 235), hexc("#9c3f3a"), hexc("#f08a80", 95)
    eyes = [(hx - 12, -1)] if view == "side" else [(hx - 10.5, -1), (hx + 10.5, 1)]
    for ex, sgn in eyes:
        ey = hy + 6
        rx = 4.6 if view == "side" else 5.6
        L.paint(Mask().ell(ex, ey, rx, 6.4), hexc("#fbf8f4"), None, None)
        L.paint(Mask().ell(ex - (1.0 if view == "side" else 0), ey + 0.8, rx - 1.0, 5.4), iris, None, None)
        L.paint(Mask().ell(ex - (1.0 if view == "side" else 0), ey + 1.4, rx - 2.6, 3.2), pupil, None, None)
        L.paint(Mask().ell(ex - 1.8, ey - 1.6, 1.9, 2.0), hexc("#ffffff"), None, None)
        L.paint(Mask().ell(ex + 1.6, ey + 3.0, 0.9, 0.9), hexc("#ffffff", 220), None, None)
        L.stroke([(ex - rx - 0.6, ey - 2.4), (ex - 1.5, ey - 6.2), (ex + rx + 0.4, ey - 3.6)], 1.8, lash)
        wing = ex + sgn * (rx + 1.6) if view != "side" else ex - rx - 1.6
        L.stroke([(ex + sgn * rx if view != "side" else ex - rx, ey - 3.6), (wing, ey - 5.2)], 1.4, lash)
        L.stroke([(ex - 4.5, ey - 10.5), (ex, ey - 12), (ex + 4.5, ey - 11)], 1.6, brow)
        bx = ex - 4 if view == "side" else ex + sgn * 4.5
        L.paint(Mask().ell(bx, hy + 15.5, 4.6, 2.6), blush, None, None, soft=0.8)
    if view == "side":
        L.stroke([(hx - 19, hy + 21), (hx - 15, hy + 22)], 1.5, mouth)
    else:
        L.stroke([(hx - 1.5, hy + 13.5), (hx + 0.5, hy + 14)], 1.3, hexc("#b06a52", 170))
        L.paint(Mask().poly([(hx - 4, hy + 19.5), (hx + 4, hy + 19.5), (hx + 2.2, hy + 22), (hx - 2.2, hy + 22)]),
                hexc("#8e3434"), None, None)
        L.paint(Mask().ell(hx, hy + 21.5, 2.0, 0.8), hexc("#e07d76"), None, None)


def hair_cap(p, extra_down=0.0):
    hx, hy = p["head"]
    m = Mask()
    if p["view"] == "side":
        m.ell(hx + 3, hy - 6, 27, 25.5)
        m.poly([(hx - 40, hy - 7), (hx + 4, hy - 7), (hx + 4, hy + 40), (hx - 40, hy + 40)], v=0)  # free the face
        m.poly([(hx - 26, hy - 9), (hx - 22, hy - 1), (hx - 15, hy - 8), (hx - 10, hy + 1), (hx - 4, hy - 8),
                (hx + 2, hy + 4), (hx + 2, hy - 14), (hx - 22, hy - 20)])
        m.poly([(hx + 2, hy - 10), (hx + 24, hy - 12), (hx + 25, hy + 13 + extra_down), (hx + 12, hy + 16 + extra_down),
                (hx + 4, hy + 6)])
    elif p["view"] == "back":
        m.ell(hx, hy - 5, 28, 26.5)
        m.poly([(hx - 26, hy - 4), (hx + 26, hy - 4), (hx + 23, hy + 15 + extra_down), (hx + 8, hy + 19 + extra_down),
                (hx, hy + 14 + extra_down), (hx - 8, hy + 19 + extra_down), (hx - 23, hy + 15 + extra_down)])
    else:
        m.ell(hx, hy - 6, 28, 25.5)
        m.poly([(hx - 40, hy - 8), (hx + 40, hy - 8), (hx + 40, hy + 40), (hx - 40, hy + 40)], v=0)
        # fringe locks
        m.poly([(hx - 27, hy - 10), (hx - 26, hy + 6), (hx - 21, hy - 2), (hx - 17, hy - 1), (hx - 12, hy - 7),
                (hx - 6, hy - 2), (hx - 1, hy - 8), (hx + 6, hy - 3), (hx + 10, hy - 9), (hx + 17, hy - 2),
                (hx + 21, hy - 3), (hx + 26, hy + 6), (hx + 27, hy - 10)])
    return m


def draw_hair_front(L, p, long_hair):
    hx, hy = p["head"]
    m = hair_cap(p)
    if long_hair and p["view"] == "front":
        m.limb([(hx - 24, hy - 6), (hx - 25.5, hy + 14), (hx - 23, hy + 34)], [5.5, 6, 4])
        m.limb([(hx + 24, hy - 6), (hx + 25.5, hy + 14), (hx + 23, hy + 34)], [5.5, 6, 4])
    if long_hair and p["view"] == "side":
        m.limb([(hx + 6, hy - 6), (hx + 14, hy + 14), (hx + 16, hy + 30)], [8, 9, 6])
    if p["view"] == "back" and long_hair:
        return  # the long back layer covers it
    L.paint(m, g(BASE), g(SHADE), g(OUT), ow=2.2, band=4.5)
    # strand lines + sheen
    if p["view"] == "front":
        for x0, x1 in ((-14, -9), (2, 4), (14, 11)):
            L.stroke([(hx + x0, hy - 26), (hx + x1, hy - 10)], 1.1, g(SHADE, 200))
        sheen = Mask().ell(hx - 9, hy - 21, 11, 4.6)
    elif p["view"] == "side":
        L.stroke([(hx - 6, hy - 25), (hx - 12, hy - 10)], 1.1, g(SHADE, 200))
        sheen = Mask().ell(hx - 3, hy - 22, 11, 4.4)
    else:
        sheen = Mask().ell(hx - 8, hy - 18, 12, 5)
    L.gloss(sheen, g(HI, 200), m)


def draw_hair_back(L, p):
    hx, hy = p["head"]
    m = Mask()
    view = p["view"]
    if view == "front":
        m.rrect(hx - 29, hy - 12, hx + 29, hy + 46, 16)
        m.poly([(hx - 29, hy + 40), (hx - 22, hy + 54), (hx - 14, hy + 46), (hx + 14, hy + 46), (hx + 22, hy + 54),
                (hx + 29, hy + 40)])
    elif view == "side":
        m.ell(hx + 8, hy - 2, 24, 26)
        m.limb([(hx + 12, hy), (hx + 19, hy + 26), (hx + 17, hy + 50)], [18, 15, 9])
    else:
        m.ell(hx, hy - 5, 28.5, 27)
        m.limb([(hx, hy), (hx, hy + 30), (hx, hy + 52)], [27, 24, 16])
        m.poly([(hx - 22, hy + 50), (hx - 12, hy + 64), (hx, hy + 56), (hx + 12, hy + 64), (hx + 22, hy + 50)])
    L.paint(m, g(SHADE if view == "front" else BASE), g(DEEP if view == "front" else SHADE), g(OUT), ow=2.2, band=4.5)
    if view == "back":
        for x in (-12, 0, 12):
            L.stroke([(hx + x, hy - 10), (hx + x * 1.2, hy + 50)], 1.1, g(SHADE, 200))
        L.gloss(Mask().ell(hx - 8, hy - 18, 12, 5), g(HI, 200), m)
    elif view == "side":
        L.gloss(Mask().ell(hx + 10, hy + 18, 4, 12), g(HI, 150), m)


def draw_top(L, p, long_sleeve, front_sleeve_only=False):
    sleeve = "long" if long_sleeve else "short"
    if front_sleeve_only:
        if p["arm_front"]:
            L.paint(arm_mask(p["arm_front"], sleeve), g(BASE), g(SHADE), band=3.5)
        return
    side = p["view"] == "side"
    hx, hy = p["head"]
    sy = p["sy"]
    for arm in p["arms_back"]:
        L.paint(arm_mask(arm, sleeve), g(SHADE if side else BASE), g(DEEP if side else SHADE), band=3.5)
    torso = [(x + (2 if x > 128 else -2), y - 2 if i < 2 else y) for i, (x, y) in enumerate(p["torso"])]
    m = Mask().poly(torso)
    if side:
        m.ell(hx + 2, sy + 4, 13, 7)
    else:
        m.ell(hx - 13, sy + 4, 9, 7).ell(hx + 13, sy + 4, 9, 7)
        m.ell(hx, sy + 1, 7.5, 5.5, v=0)  # neckline
    L.paint(m, g(BASE), g(SHADE), band=6)
    if not side and p["view"] == "front":
        L.stroke([(hx - 7.5, sy + 1), (hx, sy + 6.5), (hx + 7.5, sy + 1)], 1.6, g(OUT))
    elif side:
        L.stroke([(hx - 9, sy + 0.5), (hx - 2, sy + 3)], 1.4, g(OUT))
    hem = sy + 43
    xl, xr = (114, 144) if not side else (114, 142)
    L.stroke([(xl, hem - 3), (xr, hem - 3)], 1.3, g(SHADE))
    if not side:
        L.stroke([(hx - 6, sy + 20), (hx - 4, sy + 32)], 1.1, g(SHADE, 210))


def draw_trousers(L, p, long):
    side = p["view"] == "side"
    kind = "long" if long else "shorts"
    for leg in sorted(p["legs"], key=lambda l: not l["back"]):
        L.paint(leg_mask(leg, kind), g(SHADE if leg["back"] else BASE), g(DEEP if leg["back"] else SHADE), band=3.5)
    L.paint(Mask().poly(p["pelvis"]), g(BASE), g(SHADE), band=4)
    sy = p["sy"]
    xl, xr = (113, 143) if not side else (116, 140)
    L.stroke([(xl, sy + 39), (xr, sy + 39)], 1.4, g(DEEP))
    if not side:
        L.stroke([(128, sy + 41), (128, sy + 50)], 1.1, g(SHADE))


def draw_shoes(L, p):
    side = p["view"] == "side"
    for leg in sorted(p["legs"], key=lambda l: not l["back"]):
        fx, fy = leg["foot"]
        back = leg["back"]
        m = Mask()
        if side:
            m.rrect(fx - 12.5, fy - 7, fx + 6, fy + 3.5, 5).ell(fx - 9, fy - 1.5, 5, 5)
        else:
            m.rrect(fx - 7.5, fy - 7, fx + 7.5, fy + 4, 5.5)
        L.paint(m, g(SHADE if back else BASE), g(DEEP if back else SHADE), band=2.5)
        sole = Mask()
        if side:
            sole.rrect(fx - 13, fy + 1, fx + 6.5, fy + 4.2, 1.5)
        else:
            sole.rrect(fx - 8, fy + 1.2, fx + 8, fy + 4.6, 1.5)
        L.paint(sole, g(OUT + 30), None, None)
        L.gloss(Mask().ell(fx - (8 if side else 2.5), fy - 4.5, 3.5, 1.6), g(HI, 170), m)


def draw_hat(L, p):
    hx, hy = p["head"]
    straw, shade, deep, line = hexc("#ecd79f"), hexc("#cfb06c"), hexc("#b0904f"), hexc("#7d6534")
    top = (hx, hy - 58)
    rim_y = hy - 7
    m = Mask().poly([(hx - 54, rim_y), top, (hx + 54, rim_y)]).ell(hx, rim_y, 54, 8)
    L.paint(m, straw, shade, line, ow=2.0, band=7)
    for k in (0.32, 0.55, 0.78):
        y = top[1] + (rim_y - top[1]) * k
        half = 54 * k
        L.stroke([(hx - half + 2, y + 1), (hx, y + 3.5), (hx + half - 2, y + 1)], 1.1, deep)
    L.gloss(Mask().poly([(hx - 3, top[1] + 8), (hx - 30, rim_y - 4), (hx - 20, rim_y - 4)]), hexc("#fff4d2", 170), m)
    if p["view"] == "front":
        L.stroke([(hx - 24, rim_y + 6), (hx - 21, hy + 22), (hx - 8, hy + 30)], 1.1, hexc("#c0474a", 210))
        L.stroke([(hx + 24, rim_y + 6), (hx + 21, hy + 22), (hx + 8, hy + 30)], 1.1, hexc("#c0474a", 210))
    elif p["view"] == "side":
        L.stroke([(hx + 4, rim_y + 6), (hx + 2, hy + 22), (hx - 8, hy + 29)], 1.1, hexc("#c0474a", 210))


def draw_shadow(L):
    m = Mask().ell(128, 221, 30, 8)
    im = m.im.filter(ImageFilter.GaussianBlur(3 * SS)).point(lambda v: v * 85 // 255)
    L.img.alpha_composite(Image.composite(_solid((W, W), (20, 30, 20, 255)), Image.new("RGBA", (W, W), (0, 0, 0, 0)), im))


VIEW_OF = {"down": "front", "up": "back", "left": "side", "right": "side"}


def render_layer(layer, direction, anim, f):
    p = pose(VIEW_OF[direction], anim, f)
    L = Layer()
    if layer == "shadow":
        draw_shadow(L)
    elif layer == "body":
        draw_body(L, p)
    elif layer == "arm_front":
        draw_body(L, p, front_arm_only=True)
    elif layer == "face":
        draw_face(L, p)
    elif layer in ("hair_short_front", "hair_long_front"):
        draw_hair_front(L, p, layer == "hair_long_front")
    elif layer == "hair_long_back":
        draw_hair_back(L, p)
    elif layer in ("top_tshirt", "top_longsleeve"):
        draw_top(L, p, layer == "top_longsleeve")
    elif layer in ("sleeve_tshirt", "sleeve_longsleeve"):
        draw_top(L, p, layer == "sleeve_longsleeve", front_sleeve_only=True)
    elif layer in ("trousers_long", "trousers_shorts"):
        draw_trousers(L, p, layer == "trousers_long")
    elif layer == "shoes":
        draw_shoes(L, p)
    elif layer == "hat_non_la":
        draw_hat(L, p)
    else:
        raise KeyError(layer)
    img = L.result()
    if direction == "right":
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    return img


def render_sheet(layer):
    sheet = Image.new("RGBA", (FRAME * COLS, FRAME * len(DIRECTIONS)), (0, 0, 0, 0))
    for row, d in enumerate(DIRECTIONS):
        for anim, (start, count) in ANIMS.items():
            for f in range(count):
                sheet.paste(render_layer(layer, d, anim, f), ((start + f) * FRAME, row * FRAME))
    return sheet
