"""deco.py — bối cảnh và chữ trang trí của Nub. Dùng cùng stick.py trong scenes_pX.py.

Bối cảnh (vẽ bằng nền CSS nên bộ kiểm không tính là vật, không cần s.ok):
    deco.backdrop(s, "desert" | "office" | "board" | "night" | "lab" | "paper" | "town")
Chữ và đồ vật:
    deco.label(s, i, x, y, "chữ <b>nhấn</b>", size, t, underline=True)    chữ + gạch chân vẽ tay
    deco.tag(s, i, x, y, "1947", size, t)                                 nhãn đỏ nảy vào
    deco.note(s, i, x, y, w, html, t, color="#fff4b8", tilt=-2)          giấy note có băng keo
    deco.file(s, i, x, y, w, html, t)                                     bìa hồ sơ
    deco.stamp(s, i, x, y, "CLASSIFIED", t, size=72)                     con dấu đỏ đóng xuống + rung
    deco.polaroid(s, i, x, y, w, svg_inner, caption, t, tilt=3)          ảnh chụp lấy liền (vẽ)
    deco.arrow(s, i, x1, y1, x2, y2, t, bend=60)                          mũi tên vẽ tay
    deco.string(s, i, [(x,y), …], t)                                      dây đỏ nối các ghim
    deco.burst(s, i, cx, cy, t, r=90)                                     tia nổ / loé sáng
    deco.qmarks(s, i, x, y, t)                                            dấu ? bay lên
    deco.icon(name) → svg trong (ufo · balloon · moon · pyramid · eye · camera · rocket · pin)
"""
import re
from urllib.parse import quote

INK, RED, YEL = "#22201c", "#e2553a", "#ffd84a"


def _bg(svg, w=1920, h=1080):
    return f"url('data:image/svg+xml,{quote(svg, safe='')}')"


def _svg(body, w=1920, h=1080): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">{body}</svg>'


GRAIN = ''.join(f'<circle cx="{(i * 397) % 1920}" cy="{(i * 263) % 1080}" r="{1 + i % 3}" fill="{INK}" opacity=".05"/>' for i in range(160))
SCENES = {
    "paper": GRAIN + '<path d="M120 140 l14 0 m-7 -7 l0 14 M1760 200 l14 0 m-7 -7 l0 14 M1650 900 l14 0 m-7 -7 l0 14 M260 940 l14 0 m-7 -7 l0 14" stroke="#e2553a" stroke-width="4" stroke-linecap="round" opacity=".5"/>',
    "desert": ('<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f7c59f"/><stop offset=".7" stop-color="#fbe3c4"/></linearGradient></defs>'
               '<rect width="1920" height="1080" fill="url(#g)"/><circle cx="660" cy="200" r="80" fill="#ffd84a" opacity=".85"/>'
               '<path d="M0 760 L180 760 L230 650 L420 650 L470 760 L1240 760 L1290 620 L1560 620 L1610 760 L1920 760 L1920 1080 L0 1080Z" fill="#e8a87c" opacity=".55"/>'
               '<path d="M0 880 Q480 840 960 870 T1920 860 L1920 1080 L0 1080Z" fill="#f2d3a2" stroke="#22201c" stroke-width="5"/>'
               '<g stroke="#22201c" stroke-width="5" fill="#8fb573" stroke-linejoin="round"><path d="M1790 880 L1790 720 Q1790 696 1810 696 Q1830 696 1830 720 L1830 880Z"/><path d="M1790 790 L1760 790 Q1748 790 1748 776 L1748 748" fill="none"/><path d="M1830 770 L1856 770 Q1868 770 1868 756 L1868 730" fill="none"/></g>'
               + GRAIN),
    "night": ('<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c9c4e8"/><stop offset=".75" stop-color="#f3dccb"/></linearGradient></defs>'
              '<rect width="1920" height="1080" fill="url(#g)"/><circle cx="1600" cy="210" r="70" fill="#fff8e1" stroke="#22201c" stroke-width="5"/><circle cx="1625" cy="190" r="70" fill="#d3cdea"/>'
              + ''.join(f'<path d="M{x} {y} l0 -10 m0 20 l0 -10 m-10 0 l20 0" stroke="#fff" stroke-width="4" stroke-linecap="round"/>' for x, y in ((180, 140), (420, 260), (760, 120), (1020, 300), (1300, 150), (1820, 380), (600, 420)))
              + '<path d="M0 880 Q480 850 960 875 T1920 865 L1920 1080 L0 1080Z" fill="#b9c7a3" stroke="#22201c" stroke-width="5"/>' + GRAIN),
    "office": ('<rect width="1920" height="1080" fill="#efe4cf"/><rect y="860" width="1920" height="220" fill="#c9a77c" stroke="#22201c" stroke-width="5"/>'
               '<path d="M0 860 L1920 860" stroke="#22201c" stroke-width="5"/><g stroke="#22201c" stroke-width="5"><rect x="1500" y="140" width="300" height="230" fill="#cfe6f2"/><path d="M1650 140 L1650 370 M1500 255 L1800 255" fill="none"/>'
               '<rect x="120" y="560" width="200" height="300" fill="#9aa5ad"/><path d="M120 660 L320 660 M120 760 L320 760 M195 605 L245 605 M195 705 L245 705 M195 805 L245 805" fill="none"/></g>'
               + GRAIN),
    "board": ('<rect width="1920" height="1080" fill="#e9dcc3"/><rect x="40" y="40" width="1840" height="1000" rx="18" fill="#c99a63" stroke="#22201c" stroke-width="8"/>'
              + ''.join(f'<circle cx="{(i * 173) % 1800 + 60}" cy="{(i * 311) % 960 + 60}" r="3" fill="#8a6234" opacity=".55"/>' for i in range(120))
              + '<rect x="40" y="40" width="1840" height="1000" rx="18" fill="none" stroke="#7a542b" stroke-width="22" opacity=".45"/>'),
    "lab": ('<rect width="1920" height="1080" fill="#e3eef0"/><path d="M0 860 L1920 860" stroke="#22201c" stroke-width="5"/><rect y="860" width="1920" height="220" fill="#b8cdd1"/>'
            '<g stroke="#22201c" stroke-width="5" fill="#fff"><rect x="1450" y="520" width="360" height="340"/><path d="M1490 520 L1490 400 L1540 400 L1540 520 M1600 520 L1600 440 Q1630 400 1660 440 L1660 520" fill="#bfe3c9"/></g>' + GRAIN),
    "town": ('<rect width="1920" height="1080" fill="#f3e6cf"/><g stroke="#22201c" stroke-width="5"><rect x="80" y="420" width="260" height="440" fill="#e6b89c"/><rect x="380" y="320" width="220" height="540" fill="#c9d6a8"/>'
             '<rect x="1500" y="380" width="320" height="480" fill="#b9cde3"/><path d="M80 420 L210 330 L340 420" fill="#c8553d"/></g>'
             + ''.join(f'<rect x="{x}" y="{y}" width="44" height="54" fill="#fff8e1" stroke="#22201c" stroke-width="4"/>' for x in (120, 250, 420, 520, 1550, 1700) for y in (480, 600, 720) if not (x in (420, 520) and y == 480))
             + '<rect y="860" width="1920" height="220" fill="#bfb6a6" stroke="#22201c" stroke-width="5"/>' + GRAIN),
}


def _soft(body):
    """giữ nền và mặt đất, làm mờ đồ vật phía sau để nhân vật và chữ nổi lên"""
    parts = re.split(r'(<g |<rect x=|<circle cx=)', body, maxsplit=1)
    return body if len(parts) < 3 else parts[0] + '<g opacity=".38">' + parts[1] + parts[2] + '</g>'


def backdrop(s, kind="paper"):
    body = SCENES[kind] if kind in ("paper", "board") else _soft(SCENES[kind])
    s.html.insert(0, f'<div class="a" style="left:0;top:0;width:{s.W}px;height:{s.H}px;background:{_bg(_svg(body))} center/cover no-repeat"></div>')


def _pop(s, sel, t, d=.35, s0=.4):
    s.tw(f'tl.fromTo("{sel}",{{opacity:0,scale:{s0}}},{{opacity:1,scale:1,duration:{d},ease:"back.out(2.2)"}},{max(0, t):.3f});')


def label(s, i, x, y, text, size, t, underline=True, w=None, align="left"):
    sel = s.text(i, x, y, text, size, w=w, align=align)
    s.move_in(sel, t, dy=30, d=.4)
    if underline:
        uw = int(w or size * len(text.replace("<b>", "").replace("</b>", "")) * .42)
        s.draw(f"{i}u", x, y + int(size * 1.08), uw, 24, f"M4 12 Q{uw * .3:.0f} 2 {uw * .55:.0f} 12 T{uw - 4} 10", t + .3, dur=.45, color=RED, width=7)
    return sel


def tag(s, i, x, y, text, size, t):
    sel = s.text(i, x, y, f'<span class="tag">{text}</span>', size); _pop(s, sel, t); return sel


def note(s, i, x, y, w, inner, t, color="#fff4b8", tilt=-2, h=None):
    sel = s.card(i, x, y, w, f'<div class="tape"></div>{inner}', h=h, cls="note")
    s.tw(f'tl.set("{sel}",{{rotation:{tilt},background:"{color}"}},0);')
    s.tw(f'tl.fromTo("{sel}",{{opacity:0,y:-60,rotation:{tilt - 8}}},{{opacity:1,y:0,rotation:{tilt},duration:.5,ease:"back.out(1.8)"}},{max(0, t):.3f});')
    return sel


def file(s, i, x, y, w, inner, t, h=None):
    sel = s.card(i, x, y, w, f'<div class="file-tab">CASE FILE</div>{inner}', h=h, cls="file")
    s.move_in(sel, t, dy=120, d=.5); return sel


def stamp(s, i, x, y, text, t, size=72, tilt=-12):
    sel = s.add(i, x, y, f'<div class="stamp" style="font-size:{size}px">{text}</div>')
    s.tw(f'tl.fromTo("{sel}",{{opacity:0,scale:2.4,rotation:{tilt - 6}}},{{opacity:1,scale:1,rotation:{tilt},duration:.22,ease:"power4.in"}},{max(0, t):.3f});')
    s.shake(t + .22, 10); s.cue("stamp", t + .2)
    return sel


def polaroid(s, i, x, y, w, inner_svg, caption, t, tilt=3):
    h = int(w * 1.18)
    sel = s.add(i, x, y, f'<div class="polaroid" style="width:{w}px;height:{h}px"><div class="pic"><svg viewBox="0 0 200 160" width="100%" height="100%">{inner_svg}</svg></div><div class="pcap">{caption}</div><div class="pin"></div></div>', w=w, h=h)
    s.tw(f'tl.fromTo("{sel}",{{opacity:0,scale:.6,rotation:{tilt + 14}}},{{opacity:1,scale:1,rotation:{tilt},duration:.45,ease:"back.out(1.8)"}},{max(0, t):.3f});')
    return sel


def arrow(s, i, x1, y1, x2, y2, t, bend=60, color=RED, width=8, dur=.45):
    x0, y0 = min(x1, x2) - 40, min(y1, y2) - 40 - abs(bend); w, h = abs(x2 - x1) + 80, abs(y2 - y1) + 80 + 2 * abs(bend)
    a, b, c, d = x1 - x0, y1 - y0, x2 - x0, y2 - y0; mx, my = (a + c) / 2, (b + d) / 2 - bend
    import math
    ang = math.atan2(d - my, c - mx); L = 28
    hx1, hy1 = c - L * math.cos(ang - .5), d - L * math.sin(ang - .5); hx2, hy2 = c - L * math.cos(ang + .5), d - L * math.sin(ang + .5)
    return s.draw(i, x0, y0, w, h, f"M{a} {b} Q{mx:.0f} {my:.0f} {c} {d} M{hx1:.0f} {hy1:.0f} L{c} {d} L{hx2:.0f} {hy2:.0f}", t, dur=dur, color=color, width=width)


def string(s, i, pts, t, dur=.8):
    x0, y0 = min(p[0] for p in pts) - 20, min(p[1] for p in pts) - 40; w, h = max(p[0] for p in pts) - x0 + 20, max(p[1] for p in pts) - y0 + 60
    d = "M" + " ".join(f"{px - x0} {py - y0}" if k == 0 else f"Q{(pts[k - 1][0] + px) / 2 - x0:.0f} {(pts[k - 1][1] + py) / 2 - y0 + 30:.0f} {px - x0} {py - y0}" for k, (px, py) in enumerate(pts))
    return s.draw(i, x0, y0, w, h, d, t, dur=dur, color="#c62f2f", width=5)


def burst(s, i, cx, cy, t, r=90, color=YEL):
    import math
    d = " ".join(f"M{r + math.cos(a) * r * .45:.0f} {r + math.sin(a) * r * .45:.0f} L{r + math.cos(a) * r:.0f} {r + math.sin(a) * r:.0f}" for a in [k * math.pi / 5 for k in range(10)])
    sel = s.draw(i, cx - r, cy - r, 2 * r, 2 * r, d, t, dur=.18, color=color, width=9)
    s.tw(f'tl.to("{sel}",{{opacity:0,scale:1.3,duration:.4}},{t + .5:.3f});'); return sel


def qmarks(s, i, x, y, t):
    for k, (dx, rot, sz) in enumerate(((0, -12, 120), (110, 10, 90), (-100, 18, 76))):
        sel = s.text(f"{i}{k}", x + dx, y, '<span class="red">?</span>', sz)
        s.tw(f'tl.fromTo("{sel}",{{opacity:0,y:30,rotation:0}},{{opacity:1,y:-20 - {k * 18},rotation:{rot},duration:.5,ease:"back.out(2)"}},{t + k * .12:.3f});')
    s.ok(f"{i}*")


ICONS = {
    "ufo": '<ellipse cx="100" cy="92" rx="78" ry="22" fill="#d5dbe2" stroke="#22201c" stroke-width="5"/><path d="M58 84 Q100 30 142 84" fill="#bfe3f2" stroke="#22201c" stroke-width="5"/><circle cx="66" cy="94" r="5" fill="#ffd84a"/><circle cx="100" cy="100" r="5" fill="#ffd84a"/><circle cx="134" cy="94" r="5" fill="#ffd84a"/>',
    "balloon": '<ellipse cx="100" cy="62" rx="46" ry="52" fill="#fdfdfd" stroke="#22201c" stroke-width="5"/><path d="M100 114 L96 124 L104 124 Z M100 124 Q92 140 104 156" fill="none" stroke="#22201c" stroke-width="4"/><path d="M78 40 Q86 26 100 24" fill="none" stroke="#e2553a" stroke-width="5"/>',
    "moon": '<circle cx="100" cy="80" r="56" fill="#fff8e1" stroke="#22201c" stroke-width="5"/><circle cx="80" cy="66" r="10" fill="none" stroke="#22201c" stroke-width="4"/><circle cx="118" cy="98" r="7" fill="none" stroke="#22201c" stroke-width="4"/>',
    "pyramid": '<path d="M100 20 L176 140 L24 140 Z" fill="#e9c46a" stroke="#22201c" stroke-width="5"/><path d="M100 20 L118 140" stroke="#22201c" stroke-width="4"/><circle cx="100" cy="70" r="12" fill="#fff" stroke="#22201c" stroke-width="4"/><circle cx="100" cy="70" r="5" fill="#22201c"/>',
    "eye": '<path d="M20 80 Q100 10 180 80 Q100 150 20 80 Z" fill="#fff" stroke="#22201c" stroke-width="5"/><circle cx="100" cy="80" r="28" fill="#3f7cac" stroke="#22201c" stroke-width="5"/><circle cx="100" cy="80" r="11" fill="#22201c"/>',
    "camera": '<rect x="30" y="50" width="140" height="90" rx="12" fill="#9aa5ad" stroke="#22201c" stroke-width="5"/><circle cx="100" cy="95" r="30" fill="#fff" stroke="#22201c" stroke-width="5"/><rect x="70" y="34" width="50" height="18" fill="#9aa5ad" stroke="#22201c" stroke-width="5"/>',
    "rocket": '<path d="M100 10 Q140 50 130 120 L70 120 Q60 50 100 10 Z" fill="#fff" stroke="#22201c" stroke-width="5"/><circle cx="100" cy="60" r="14" fill="#bfe3f2" stroke="#22201c" stroke-width="5"/><path d="M70 120 L50 150 L80 130 M130 120 L150 150 L120 130" fill="#e2553a" stroke="#22201c" stroke-width="5"/>',
    "pin": '<path d="M100 150 Q40 80 60 50 Q100 0 140 50 Q160 80 100 150 Z" fill="#e2553a" stroke="#22201c" stroke-width="5"/><circle cx="100" cy="60" r="16" fill="#fff" stroke="#22201c" stroke-width="5"/>',
}


def icon(s, i, x, y, w, name, t=None, float_=False):
    h = int(w * .8)
    sel = s.add(i, x, y, f'<svg viewBox="0 0 200 160" width="{w}" height="{h}" style="overflow:visible;display:block">{ICONS[name]}</svg>', w=w, h=h)
    if t is not None: _pop(s, sel, t)
    if float_: s.tw(f'tl.to("{sel} svg",{{y:-14,rotation:3,duration:1.1,yoyo:true,repeat:{max(1, int(s.dur / 1.1))},ease:"sine.inOut"}},0);')
    return sel
