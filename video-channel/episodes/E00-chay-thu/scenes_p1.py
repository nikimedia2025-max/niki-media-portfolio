"""Cảnh pack p1 — chạy thử phong cách Nub."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "channel")); import stick


def b01(s):
    f = stick.figure(s, "farmer", 260, 420, pose="scared", face="wow", h=500); s.show(f, 0)
    stick.bob(s, f, .2, s.dur - .5)
    s.draw("fall", 1000, 120, 500, 360, "M480 10 Q300 60 40 340", s.at("fell"), dur=.7, width=10)
    ufo = s.add("ufo", 1430, 70, '<svg width="140" height="80" viewBox="0 0 140 80" class="stick"><path d="M10 50 Q70 10 130 50 Q70 75 10 50 Z" style="fill:#d9dde2"/><path d="M45 35 Q70 0 95 35"/></svg>', w=140, h=80)
    s.show(ufo, s.at("something")); s.tw(f'tl.to("{ufo}",{{x:-440,y:330,rotation:-25,duration:.7,ease:"power1.in"}},{s.at("fell"):.3f});'); s.shake(s.at("fell") + .7, 8)
    y = s.text("year", 1080, 560, '<span class="tag">1947</span>', 90); s.scale_in(y, s.at("1947,"))
    r = s.text("where", 1080, 720, "Roswell, <b>New Mexico</b>", 96); s.move_in(r, s.at("Roswell,"))
    s.drift()


def b02(s):
    s.enter = "push"
    f = stick.figure(s, "army", 300, 400, pose="shrug", face="sly", h=520); s.show(f, 0); stick.bob(s, f, .3, s.dur - .4)
    c = s.card("note", 860, 340, 800, '<div style="font-size:96px;text-align:center">WEATHER<br>BALLOON</div>', cls="note")
    s.scale_in(c, s.at("weather"))
    s.drift()


def b03(s):
    s.enter = "wipe"
    f = stick.figure(s, "fan", 220, 380, pose="point", face="sly", h=540, hat="tinfoil"); s.show(f, 0); stick.bob(s, f, .3, s.dur - .4)
    c = s.card("file", 760, 260, 960, '<div style="font-size:48px;color:var(--muted)">CASE FILE · 1947</div><div style="font-size:96px;margin:14px 0"><span class="tag">TOP SECRET</span></div><div style="font-size:64px">buried that <b>very night</b></div>', cls="file")
    s.move_in(c, s.at("truth"))
    s.drift()


SCENES = {"p1b01": b01, "p1b02": b02, "p1b03": b03}
