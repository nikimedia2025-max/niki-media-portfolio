"""Cảnh của pack p1. Mỗi hàm một beat; công cụ: docstring của pipeline/lib/scene.py. Hình thức lấy từ channel/style.css."""


def b01(s):
    w = min(1400, s.W - 160)
    s.words("line", (s.W - w) // 2, s.H // 2 - 130, 100, w)
    s.drift()


def b02(s):
    s.enter = "push"
    w = min(1100, s.W - 260); x = (s.W - w) // 2; y = s.H // 2 - 150
    c = s.card("box", x, y, w, '<div style="font-size:64px;font-weight:700;text-align:center">scene = voice</div>', h=170)
    s.move_in(c, s.at("scene"))
    s.draw("line", x, y + 200, w, 20, f"M0 10 H{w}", s.at("word,"))
    s.drift()


def b03(s):
    s.enter = "fade"
    n = s.text("num", s.W // 2 - 80, s.H // 2 - 330, "3", 280); s.scale_in(n, .3)
    w = min(1200, s.W - 160)
    t = s.text("cta", (s.W - w) // 2, s.H // 2 + 60, "your own lines", 80, w=w, align="center"); s.show(t, s.at("your"))
    s.drift()


SCENES = {"p1b01": b01, "p1b02": b02, "p1b03": b03}
