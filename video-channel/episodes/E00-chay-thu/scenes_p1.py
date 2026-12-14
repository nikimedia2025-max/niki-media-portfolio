"""Cảnh pack p1 — chạy thử phong cách Nub (bản trang trí)."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "channel")); import stick, deco


def b01(s):
    deco.backdrop(s, "desert")
    f = stick.figure(s, "farmer", 230, 400, who="farmer", pose="stand", face="wow", h=540); stick.pop_in(s, f, .1); stick.blink(s, f)
    deco.tag(s, "year", 860, 110, "1947", 110, s.at("1947,"))
    fall = s.at("fell")
    u = deco.icon(s, "ufo", 1560, 90, 240, "ufo", s.at("something"))
    s.tw(f'tl.to("{u}",{{x:-400,y:690,rotation:-20,duration:.6,ease:"power2.in"}},{fall:.3f});')
    s.draw("trail", 1200, 120, 520, 700, "M480 40 Q400 300 130 690", fall + .05, dur=.55, color="#9aa5ad", width=14)
    s.hide("#p1b01-trail", fall + .9, .5)
    deco.burst(s, "boom", 1280, 860, fall + .6, r=120)
    s.shake(fall + .6, 14)
    stick.pose_to(s, f, "scared", fall + .65); stick.shiver(s, f, fall + .7, fall + 1.6)
    deco.qmarks(s, "q", 380, 250, fall + .8)
    deco.icon(s, "pin", 780, 300, 110, "pin", s.at("Roswell,"))
    deco.label(s, "where", 900, 300, "Roswell, <b>New Mexico</b>", 96, s.at("Roswell,"), underline=False)
    s.ok("trail", "boom", "ufo", "q*")
    s.drift()


def b02(s):
    s.enter = "push"
    deco.backdrop(s, "office")
    f = stick.figure(s, "army", 330, 360, who="soldier", pose="stand", face="sly", h=540); stick.pop_in(s, f, .15); stick.blink(s, f); stick.bob(s, f, .5, s.dur - .5)
    deco.icon(s, "bal", 1000, 90, 260, "balloon", s.at("weather"), float_=True)
    deco.note(s, "note", 1160, 330, 560, '<div style="font-size:100px;text-align:center;line-height:1">WEATHER<br>BALLOON</div>', s.at("weather"))
    stick.pose_to(s, f, "present", s.at("balloon.") - .1)
    stick.say(s, "say", 560, 230, "Nothing to see here!", s.at("balloon.") + .3, size=60)
    s.ok("say", "bal")
    s.drift()


def b03(s):
    s.enter = "wipe"
    deco.backdrop(s, "board")
    f = stick.figure(s, "fan", 150, 440, who="theorist", pose="point", face="grin", h=560); stick.pop_in(s, f, .1); stick.blink(s, f); stick.bob(s, f, .5, s.dur - .5)
    deco.polaroid(s, "p1", 700, 110, 300, deco.ICONS["ufo"], "July 1947", .2, tilt=-4)
    deco.polaroid(s, "p2", 1420, 130, 300, deco.ICONS["balloon"], "a balloon?", s.at("theorists"), tilt=5)
    deco.string(s, "str", [(850, 100), (1570, 120)], s.at("claim") , dur=.5)
    deco.file(s, "file", 860, 600, 800, '<div style="font-size:76px;line-height:1.05">the truth was<br>buried <b>that very night</b></div>', s.at("truth"))
    deco.stamp(s, "stamp", 1330, 520, "CLASSIFIED", s.at("buried"), size=60, tilt=-8)
    s.ok("stamp", "str")
    s.drift()


SCENES = {"p1b01": b01, "p1b02": b02, "p1b03": b03}
