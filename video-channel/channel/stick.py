"""stick.py — nhân vật người que của Nub. Dùng trong scenes_pX.py:

    import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "channel")); import stick, deco
    f = stick.figure(s, "bob", x, y, who="theorist", pose="point", face="sly", h=520)
    stick.pop_in(s, f, t) · stick.walk_in(s, f, t, dx=-600) · stick.bob(s, f, t0, t1) · stick.blink(s, f)
    stick.wave(s, f, t) · stick.jump(s, f, t) · stick.shiver(s, f, t0, t1) · stick.pose_to(s, f, "shrug", t)
    stick.say(s, "q", x, y, "?!", t)     # bong bóng chữ / dấu hỏi trên đầu

Hộp nhân vật: rộng h*0.64, cao h; (x, y) là góc trên trái, chân chạm đáy hộp.
who   (vai có sẵn, xem CAST): nub · theorist · farmer · soldier · agent · scientist · detective · reporter · alien · plain
pose: stand · point · shrug · think · scared · arms_up · hips · present · hold
face: smile · grin · wow · worry · sly · flat · angry · scared
Có thể ghi đè: shirt="#hex", hat="tinfoil|detective|army|farmer|cap|fedora|none", glasses=True, mustache=True, tie="#hex".
"""
SH = (80, 94)          # vai
ARMS = {               # (khuỷu, bàn tay) cho tay trái, tay phải
    "stand":   ((64, 130, 58, 164), (96, 130, 102, 164)),
    "point":   ((64, 130, 58, 164), (118, 84, 152, 70)),
    "shrug":   ((54, 110, 42, 84), (106, 110, 118, 84)),
    "think":   ((64, 130, 58, 164), (110, 124, 92, 78)),
    "scared":  ((50, 78, 40, 50), (110, 78, 120, 50)),
    "arms_up": ((58, 60, 46, 22), (102, 60, 114, 22)),
    "hips":    ((54, 122, 70, 150), (106, 122, 90, 150)),
    "present": ((64, 130, 58, 164), (114, 112, 146, 102)),
    "hold":    ((60, 126, 92, 120), (100, 126, 110, 118)),
}
SKIN, INK = "#fff6e6", "var(--ink)"
CAST = {
    "nub":       dict(shirt="#e2553a", hat="cap", hat_color="#22201c", badge="?"),
    "theorist":  dict(shirt="#7a5ea8", hat="tinfoil"),
    "farmer":    dict(shirt="#c9853c", hat="farmer", mustache=True),
    "soldier":   dict(shirt="#5b7042", hat="army"),
    "agent":     dict(shirt="#2b2d33", hat="fedora", glasses="shades", tie="#e2553a"),
    "scientist": dict(shirt="#ffffff", glasses=True),
    "detective": dict(shirt="#8a6a43", hat="detective"),
    "reporter":  dict(shirt="#3f7cac", hat="fedora", hat_color="#6b5a44"),
    "alien":     dict(shirt="#9ad0a8", skin="#9be38f", hat="antenna"),
    "plain":     dict(),
}


def _arm(cls, e):
    ex, ey, hx, hy = e
    return (f'<g class="{cls}"><path d="M{SH[0]} {SH[1]} L{ex} {ey} L{hx} {hy}" class="limb"/>'
            f'<circle cx="{hx}" cy="{hy}" r="7" class="hand"/></g>')


def _face(face):
    dot = lambda x, y, r=4: f'<circle cx="{x}" cy="{y}" r="{r}" class="ink"/>'
    big = lambda x, y: f'<circle cx="{x}" cy="{y}" r="8" style="fill:#fff" class="line3"/><circle cx="{x + 1}" cy="{y + 1}" r="3.6" class="ink"/>'
    F = {
        "smile":  dot(69, 45) + dot(91, 45) + '<path d="M69 59 Q80 69 91 59" class="line4"/>',
        "grin":   dot(69, 44) + dot(91, 44) + '<path d="M66 56 Q80 56 94 56 Q90 72 80 72 Q70 72 66 56 Z" style="fill:#7a2a1e" class="line3"/><path d="M70 57 L90 57 L88 61 L72 61 Z" style="fill:#fff"/>',
        "wow":    big(69, 44) + big(91, 44) + '<ellipse cx="80" cy="64" rx="5" ry="7" class="ink"/><path d="M60 30 Q68 25 76 29 M84 29 Q92 25 100 30" class="line3"/>',
        "worry":  dot(69, 46) + dot(91, 46) + '<path d="M61 37 L75 33 M85 33 L99 37" class="line3"/><path d="M68 63 Q74 58 80 62 Q86 66 92 61" class="line4"/>',
        "sly":    '<path d="M62 44 L76 44 M84 44 L98 44" class="line4"/>' + dot(72, 47, 3) + dot(94, 47, 3) + '<path d="M84 32 L98 28" class="line3"/><path d="M70 60 Q82 64 93 55" class="line4"/>',
        "flat":   dot(69, 45) + dot(91, 45) + '<path d="M71 61 L89 61" class="line4"/>',
        "angry":  dot(69, 47) + dot(91, 47) + '<path d="M60 34 L76 41 M84 41 L100 34" class="line4"/><path d="M69 65 Q80 57 91 65" class="line4"/>',
        "scared": big(69, 44) + big(91, 44) + '<path d="M67 64 L72 60 L77 64 L82 60 L87 64 L92 60" class="line3"/><path d="M106 34 Q110 42 106 46" style="fill:#8fd3ff;stroke:none"/>',
    }
    blush = '<ellipse cx="62" cy="57" rx="6" ry="3.5" style="fill:#f4978e;opacity:.55"/><ellipse cx="98" cy="57" rx="6" ry="3.5" style="fill:#f4978e;opacity:.55"/>'
    return f'<g class="eyes">{F[face]}</g>{blush}'


def _hat(kind, color=None):
    c = color
    return {
        "tinfoil":   '<path d="M52 26 L80 -14 L108 26 Z" style="fill:#d5dbe2" class="line4"/><path d="M66 18 L80 -6 M80 22 L86 2 M94 20 L90 6" style="stroke:#fff;stroke-width:3;fill:none"/>',
        "detective": f'<path d="M48 26 Q50 2 80 0 Q110 2 112 26 Z" style="fill:{c or "#8b6b45"}" class="line4"/><path d="M50 22 L110 22" style="stroke:#5a4630;stroke-width:6"/><path d="M106 24 L126 30" class="line4"/>',
        "army":      f'<path d="M50 26 Q52 2 80 2 Q108 2 110 26 Z" style="fill:{c or "#5b7042"}" class="line4"/><path d="M48 26 L116 26 L104 32 L48 30 Z" style="fill:#3e4d2e" class="line3"/><circle cx="80" cy="14" r="4" style="fill:#ffd84a"/>',
        "farmer":    f'<ellipse cx="80" cy="24" rx="46" ry="9" style="fill:{c or "#e9c46a"}" class="line4"/><path d="M58 24 Q60 0 80 0 Q100 0 102 24 Z" style="fill:{c or "#e9c46a"}" class="line4"/><path d="M59 18 L101 18" style="stroke:#c8553d;stroke-width:5"/>',
        "cap":       f'<path d="M52 26 Q54 4 80 4 Q106 4 108 26 Z" style="fill:{c or "#e2553a"}" class="line4"/><path d="M100 24 Q120 22 130 28 L104 30 Z" style="fill:{c or "#e2553a"}" class="line3"/>',
        "fedora":    f'<ellipse cx="80" cy="24" rx="40" ry="7" style="fill:{c or "#2b2d33"}" class="line3"/><path d="M58 24 Q58 -2 80 0 Q102 -2 102 24 Z" style="fill:{c or "#2b2d33"}" class="line3"/><path d="M59 19 L101 19" style="stroke:#e2553a;stroke-width:5"/>',
        "antenna":   '<path d="M70 20 L60 -4 M90 20 L100 -4" class="line4"/><circle cx="60" cy="-6" r="6" style="fill:#ffd84a" class="line3"/><circle cx="100" cy="-6" r="6" style="fill:#ffd84a" class="line3"/>',
    }.get(kind, "")


def svg(pose="stand", face="smile", who="plain", **o):
    k = {**CAST.get(who, {}), **o}
    shirt, skin = k.get("shirt"), k.get("skin", SKIN)
    la, ra = ARMS[pose]
    body = (f'<path d="M64 88 Q80 80 96 88 L101 160 Q80 167 59 160 Z" style="fill:{shirt}" class="line5"/>' if shirt else '<path d="M80 78 L80 160" class="limb"/>')
    tie = f'<path d="M80 88 L74 96 L80 130 L86 96 Z" style="fill:{k["tie"]}" class="line3"/>' if k.get("tie") else ""
    badge = f'<circle cx="80" cy="118" r="13" style="fill:#fff" class="line3"/><text x="80" y="126" text-anchor="middle" style="font:700 22px var(--font);fill:var(--ink)">{k["badge"]}</text>' if k.get("badge") else ""
    gl = k.get("glasses")
    glasses = ('<path d="M58 42 L102 42" class="line3"/><rect x="58" y="36" width="18" height="13" rx="4" class="ink"/><rect x="84" y="36" width="18" height="13" rx="4" class="ink"/>' if gl == "shades"
               else '<circle cx="69" cy="45" r="10" class="line3" style="fill:none"/><circle cx="91" cy="45" r="10" class="line3" style="fill:none"/><path d="M79 45 L81 45" class="line3"/>' if gl else "")
    mus = '<path d="M66 56 Q73 50 80 55 Q87 50 94 56 Q87 60 80 57 Q73 60 66 56 Z" class="ink"/>' if k.get("mustache") else ""
    return (f'<svg class="stick" viewBox="0 -20 160 270" width="100%" height="100%" style="overflow:visible;display:block">'
            f'<ellipse cx="80" cy="236" rx="46" ry="8" style="fill:rgba(34,32,28,.13);stroke:none"/>'
            f'<g class="legs"><path d="M80 158 L64 230 L50 231 M80 158 L96 230 L110 231" class="limb"/></g>'
            f'{body}{tie}{badge}<g class="arms">{_arm("arm-l", la)}{_arm("arm-r", ra)}</g>'
            f'<g class="head"><circle cx="80" cy="46" r="31" style="fill:{skin}" class="line5"/>{_face(k.get("face", face))}{glasses}{mus}{_hat(k.get("hat"), k.get("hat_color"))}</g></svg>')


def figure(s, i, x, y, who="plain", pose="stand", face="smile", h=480, flip=False, **o):
    w = int(h * .64)
    inner = f'<div class="fig" style="width:{w}px;height:{h}px;{"transform:scaleX(-1)" if flip else ""}">{svg(pose, face, who, **o)}</div>'
    return s.add(i, x, y, inner, w=w, h=h)


# ---------- chuyển động ----------
def pop_in(s, sel, t, d=.5):
    s.tw(f'tl.fromTo("{sel}",{{opacity:0,scale:.3,y:40}},{{opacity:1,scale:1,y:0,duration:{d},ease:"back.out(2)",transformOrigin:"50% 100%"}},{max(0, t):.3f});')


def walk_in(s, sel, t, dx=-600, d=.9):
    s.tw(f'tl.fromTo("{sel}",{{x:{dx},opacity:1}},{{x:0,duration:{d},ease:"power2.out"}},{max(0, t):.3f});')
    n = max(2, int(d / .15))
    s.tw(f'tl.fromTo("{sel} .stick",{{rotation:-5,y:0}},{{rotation:5,y:-8,duration:.15,yoyo:true,repeat:{n - 1},ease:"sine.inOut",transformOrigin:"50% 100%"}},{max(0, t):.3f});')
    s.tw(f'tl.set("{sel} .stick",{{rotation:0,y:0}},{t + d:.3f});')


def bob(s, sel, t0, t1, amp=6):
    n = max(1, int((t1 - t0) / .9))
    s.tw(f'tl.to("{sel} .head",{{y:-{amp},rotation:3,transformOrigin:"80px 70px",duration:.45,yoyo:true,repeat:{n * 2 - 1},ease:"sine.inOut"}},{max(0, t0):.3f});')


def blink(s, sel, times=None):
    for t in (times or [x * 2.7 + 1.1 for x in range(int(s.dur // 2.7))]):
        s.tw(f'tl.to("{sel} .eyes",{{scaleY:.1,transformOrigin:"80px 45px",duration:.06,yoyo:true,repeat:1}},{t:.3f});')


def wave(s, sel, t, n=2):
    s.tw(f'tl.to("{sel} .arm-r",{{rotation:-28,transformOrigin:"80px 94px",duration:.16,yoyo:true,repeat:{n * 2 - 1},ease:"sine.inOut"}},{t:.3f});')


def jump(s, sel, t, hgt=60):
    s.tw(f'tl.to("{sel} .stick",{{y:-{hgt},duration:.18,yoyo:true,repeat:1,ease:"power2.out"}},{t:.3f});')


def shiver(s, sel, t0, t1):
    n = max(2, int((t1 - t0) / .06))
    s.tw(f'tl.fromTo("{sel} .stick",{{x:-3}},{{x:3,duration:.06,yoyo:true,repeat:{n - 1},ease:"none"}},{t0:.3f});')
    s.tw(f'tl.set("{sel} .stick",{{x:0}},{t1:.3f});')


def pose_to(s, sel, pose, t, d=.25):
    """đổi tư thế tay mượt (nội suy toạ độ khuỷu/bàn tay)"""
    for cls, e in (("arm-l", ARMS[pose][0]), ("arm-r", ARMS[pose][1])):
        ex, ey, hx, hy = e
        s.tw(f'tl.to("{sel} .{cls} path",{{attr:{{d:"M{SH[0]} {SH[1]} L{ex} {ey} L{hx} {hy}"}},duration:{d},ease:"back.out(1.6)"}},{t:.3f});')
        s.tw(f'tl.to("{sel} .{cls} circle",{{attr:{{cx:{hx},cy:{hy}}},duration:{d},ease:"back.out(1.6)"}},{t:.3f});')


def say(s, i, x, y, text, t, size=64, w=None):
    """bong bóng nói (chữ nằm trong khung .bubble)"""
    sel = s.add(i, x, y, f'<div class="bubble" style="font-size:{size}px">{text}</div>', w=w)
    s.tw(f'tl.fromTo("{sel}",{{opacity:0,scale:.2}},{{opacity:1,scale:1,duration:.35,ease:"back.out(2.4)",transformOrigin:"20% 100%"}},{max(0, t):.3f});')
    return sel
