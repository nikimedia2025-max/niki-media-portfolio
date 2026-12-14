"""stick.py — người que của Nub. Dùng trong scenes_pX.py:

    import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "channel")); import stick
    sel = stick.figure(s, "bob", x, y, pose="point", face="wow", h=360)
    stick.wave(s, sel, t)      # vẫy tay phải
    stick.bob(s, sel, t, t1)   # nhún nhẹ, đỡ "đứng yên quá 4 giây"
    stick.walk_in(s, sel, t, dx=-500)

Hộp người que: rộng h*0.6, cao h; (x, y) là góc trên trái. Mọi nét lấy màu --ink trong style.css.
pose: stand | point | shrug | think | scared | arms_up      face: smile | wow | worry | sly | flat
"""
POSES = {   # (tay trái, tay phải) — toạ độ trong hộp 120x200, vai ở (60,78)
    "stand":   ("M60 78 L38 120", "M60 78 L82 120"),
    "point":   ("M60 78 L38 120", "M60 78 L118 62"),
    "shrug":   ("M60 78 L30 92 L22 70", "M60 78 L90 92 L98 70"),
    "think":   ("M60 78 L38 120", "M60 78 L86 98 L66 52"),
    "scared":  ("M60 78 L26 60 L18 40", "M60 78 L94 60 L102 40"),
    "arms_up": ("M60 78 L30 28", "M60 78 L90 28"),
}
FACES = {
    "smile": '<circle class="face" cx="50" cy="38" r="1.5"/><circle class="face" cx="70" cy="38" r="1.5"/><path class="face" d="M50 48 Q60 56 70 48"/>',
    "wow":   '<circle class="face" cx="50" cy="37" r="2.5"/><circle class="face" cx="70" cy="37" r="2.5"/><circle class="face" cx="60" cy="51" r="4"/>',
    "worry": '<circle class="face" cx="50" cy="39" r="1.5"/><circle class="face" cx="70" cy="39" r="1.5"/><path class="face" d="M46 31 L54 34 M74 31 L66 34 M51 52 Q60 46 69 52"/>',
    "sly":   '<path class="face" d="M45 38 L55 38 M65 38 L75 38 M50 50 Q62 54 72 46"/>',
    "flat":  '<circle class="face" cx="50" cy="38" r="1.5"/><circle class="face" cx="70" cy="38" r="1.5"/><path class="face" d="M51 50 L69 50"/>',
}


def svg(pose="stand", face="smile", hat=None):
    la, ra = POSES[pose]
    hat_svg = {"tinfoil": '<path d="M38 26 L60 -2 L82 26 Z" style="fill:#d9dde2"/>', "detective": '<path d="M34 24 L86 24 M42 24 Q44 4 60 4 Q76 4 78 24" style="fill:#6b5a44"/>'}.get(hat, "")
    return (f'<svg class="stick" viewBox="-10 -10 140 220" width="100%" height="100%" style="overflow:visible;display:block">'
            f'<path d="M60 62 L60 135"/><path class="arm-l" d="{la}"/><path class="arm-r" d="{ra}"/>'
            f'<path d="M60 135 L40 195 M60 135 L80 195"/><circle class="head" cx="60" cy="40" r="23"/>{FACES[face]}{hat_svg}</svg>')


def figure(s, i, x, y, pose="stand", face="smile", h=360, hat=None, flip=False):
    w = int(h * .6)
    inner = f'<div style="width:{w}px;height:{h}px;{"transform:scaleX(-1)" if flip else ""}">{svg(pose, face, hat)}</div>'
    return s.add(i, x, y, inner, w=w, h=h)


def wave(s, sel, t, n=2):
    s.tw(f'tl.to("{sel} .arm-r",{{rotation:-25,transformOrigin:"60px 78px",duration:.18,yoyo:true,repeat:{n * 2 - 1},ease:"sine.inOut"}},{t:.3f});')


def bob(s, sel, t0, t1, amp=6):
    n = max(1, int((t1 - t0) / .9))
    s.tw(f'tl.to("{sel} svg",{{y:-{amp},duration:.45,yoyo:true,repeat:{n * 2 - 1},ease:"sine.inOut"}},{t0:.3f});')


def walk_in(s, sel, t, dx=-500, d=.8):
    s.tw(f'tl.fromTo("{sel}",{{x:{dx},opacity:1}},{{x:0,duration:{d},ease:"power2.out"}},{t:.3f});')
    s.tw(f'tl.fromTo("{sel} svg",{{rotation:-4}},{{rotation:4,duration:.2,yoyo:true,repeat:{max(1, int(d / .2)) - 1},ease:"sine.inOut",transformOrigin:"50% 100%"}},{t:.3f});')
    s.tw(f'tl.set("{sel} svg",{{rotation:0}},{t + d:.3f});')
