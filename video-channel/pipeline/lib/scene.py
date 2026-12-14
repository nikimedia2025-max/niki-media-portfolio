"""scene.py — dựng cảnh HTML + GSAP từ lời đọc. Không có phong cách sẵn: hình thức nằm ở channel/style.css và trong code cảnh của từng tập.

Mỗi beat một hàm nhận s (class S). Giờ trong cảnh tính bằng giây từ lúc cảnh bắt đầu; s.at("từ") = lúc từ đó được đọc.
    s.text(id, x, y, "chữ", size, w=None)      chữ rời; có w thì tự xuống dòng trong bề rộng đó
    s.card(id, x, y, w, "<p>…</p>")             khung chứa chữ — chữ LÀ CON của khung nên không thể lệch nhau
    s.image(id, x, y, w, h, "ten-file.jpg")     file trong episodes/<tập>/media/
    s.video(id, x, y, w, h, "clip.mp4", start=0)
    s.add(id, x, y, html)                       mọi thứ khác (SVG, div…)
    hiện/ẩn: s.show · s.hide · s.move_in · s.scale_in · s.draw · s.words · s.count · s.drift · s.shake
    tiếng:   s.cue("ten-thu-muc-trong-sfx", t)
    chuyển cảnh: s.enter = "cut" | "fade" | "push" | "wipe"    (cách cảnh NÀY thay cảnh trước)
    s.ok("id", …)                               chỗ chồng có chủ đích, đã xem bằng mắt → bộ kiểm bỏ qua
"""
import html, json, re
from pathlib import Path
import config

esc = lambda t: html.escape(str(t), quote=False)
norm = lambda w: re.sub(r"[^\w%$€£]", "", w).lower()
PRE, POST = .3, .3      # cảnh mới vào trước lời 0,3 s; cảnh cũ ở lại thêm 0,3 s để chuyển


class S:
    def __init__(self, beat, t, start, dur, size):
        self.id, self.beat, self.t, self.start, self.dur = beat["id"], beat, t, start, dur
        self.W, self.H = size; self.enter = "cut"
        self.html, self.js, self.cues, self.waive = [], [], [], []

    # ---- thời gian ----
    def at(self, word, n=1, off=0.0):
        hits = [w for w in self.t["words"] if norm(w["text"]) == norm(word)]
        if len(hits) < n: raise KeyError(f'{self.id}: không có từ "{word}" (lần {n}) trong lời: {" ".join(w["text"] for w in self.t["words"])}')
        return round(max(0, hits[n - 1]["start"] - self.start + off), 3)

    @property
    def speech_end(self): return round(self.t["end"] - self.start, 3)

    # ---- đặt vật ----
    def add(self, i, x, y, inner, w=None, h=None, z=None, cls=""):
        st = f"left:{x}px;top:{y}px" + (f";width:{w}px" if w else "") + (f";height:{h}px" if h else "") + (f";z-index:{z}" if z is not None else "")
        self.html.append(f'<div id="{self.id}-{i}" class="a {cls}" style="{st}">{inner}</div>')
        return f"#{self.id}-{i}"

    def text(self, i, x, y, text, size, w=None, cls="title", align="left", z=None):
        wrap = f"white-space:normal;text-wrap:balance;text-align:{align}" if w else "white-space:nowrap"
        return self.add(i, x, y, f'<div class="{cls}" style="font-size:{size}px;{wrap}">{text}</div>', w=w, z=z)

    def card(self, i, x, y, w, inner, h=None, z=None, cls=""):
        return self.add(i, x, y, inner, w=w, h=h, z=z, cls=f"card {cls}")

    def image(self, i, x, y, w, h, src, fit="cover", z=None):
        return self.add(i, x, y, f'<img src="assets/media/{src}" style="width:100%;height:100%;object-fit:{fit};display:block">', w, h, z)

    def video(self, i, x, y, w, h, src, start=0.0, z=None):
        return self.add(i, x, y, f'<video id="{self.id}-{i}-v" src="assets/media/{src}" muted playsinline data-start="0" data-duration="{self.dur}" data-media-start="{start}" '
                        f'style="width:100%;height:100%;object-fit:cover;display:block"></video>', w, h, z)

    # ---- chuyển động ----
    def tw(self, js): self.js.append(js)
    def show(self, sel, t, d=.25): self.tw(f'tl.fromTo("{sel}",{{opacity:0}},{{opacity:1,duration:{d},ease:"none"}},{max(0, t):.3f});')
    def hide(self, sel, t, d=.2): self.tw(f'tl.to("{sel}",{{opacity:0,duration:{d},ease:"none"}},{max(0, t):.3f});')

    def move_in(self, sel, t, dx=0, dy=80, d=.45, ease="power3.out", sfx=None):
        self.tw(f'tl.fromTo("{sel}",{{opacity:0,x:{dx},y:{dy}}},{{opacity:1,x:0,y:0,duration:{d},ease:"{ease}"}},{max(0, t):.3f});')
        if sfx: self.cue(sfx, t)

    def scale_in(self, sel, t, s0=.8, d=.35, ease="power3.out", sfx=None):
        self.tw(f'tl.fromTo("{sel}",{{opacity:0,scale:{s0}}},{{opacity:1,scale:1,duration:{d},ease:"{ease}"}},{max(0, t):.3f});')
        if sfx: self.cue(sfx, t)

    def draw(self, i, x, y, w, h, d, t, dur=.5, color="var(--accent)", width=8):
        """nét vẽ dần theo path SVG d (toạ độ 0..w, 0..h)"""
        sel = self.add(i, x, y, f'<svg class="stroke" width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="overflow:visible;display:block"><path d="{d}" fill="none" stroke="{color}" '
                       f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" pathLength="1000" stroke-dasharray="1000" stroke-dashoffset="1000"/></svg>')
        self.tw(f'tl.to("{sel} path",{{strokeDashoffset:0,duration:{dur},ease:"power1.inOut"}},{max(0, t):.3f});')
        return sel

    def words(self, i, x, y, size, w, text=None, align="center", cls="title"):
        """câu hiện TỪNG TỪ đúng lúc được đọc (mặc định: cả lời của beat)"""
        ws = [(k["text"], max(0, k["start"] - self.start)) for k in self.t["words"]] if text is None else text
        sel = self.text(i, x, y, " ".join(f'<span id="{self.id}-{i}w{k}" style="display:inline-block">{esc(a)}</span>' for k, (a, _) in enumerate(ws)), size, w, cls, align)
        for k, (_, t) in enumerate(ws): self.show(f"#{self.id}-{i}w{k}", t - .04, .1)
        return sel

    def count(self, sel, t0, t1, a, b, dec=0, pre="", suf=""):
        """số chạy từ a đến b trong vật sel (chữ nằm trong phần tử con cuối cùng)"""
        self.tw(f'(function(){{const e=document.querySelector("{sel}").lastElementChild,o={{v:{a}}};const f=()=>e.textContent="{pre}"+o.v.toLocaleString("en-US",{{minimumFractionDigits:{dec},maximumFractionDigits:{dec}}})+"{suf}";f();'
                f'tl.to(o,{{v:{b},duration:{t1 - t0:.3f},ease:"power2.out",onUpdate:f}},{t0:.3f});}})();')

    def drift(self, s0=1.0, s1=1.03): self.tw(f'tl.fromTo("#{self.id}-cam",{{scale:{s0}}},{{scale:{s1},duration:{self.dur:.3f},ease:"none"}},0);')

    def shake(self, t, amp=12):
        for k, f in enumerate((1, -.7, .35, 0)): self.tw(f'tl.set("#{self.id}-cam",{{x:{amp * f:.0f},y:{-amp * f * .6:.0f}}},{t + k / 15:.3f});')

    def cue(self, kind, t, db=0): self.cues.append({"kind": kind, "t": max(0, t), "db": db})
    def ok(self, *ids): self.waive += ids


# ---------- chuyển cảnh ----------
def enter_js(sid, kind, W, H):
    p = f'"#{sid}-page"'
    return {"cut": "", "fade": f'tl.fromTo({p},{{opacity:0}},{{opacity:1,duration:.4,ease:"none"}},0);',
            "push": f'tl.fromTo({p},{{x:{W}}},{{x:0,duration:.5,ease:"power3.inOut"}},0);',
            "wipe": f'tl.fromTo({p},{{clipPath:"inset(0% 100% 0% 0%)"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:.5,ease:"power2.inOut"}},0);'}[kind]


def exit_js(sid, kind, t0, W):      # cảnh cũ làm gì trong lúc cảnh mới vào
    return f'tl.to("#{sid}-page",{{x:{-W},duration:.5,ease:"power3.inOut"}},{t0:.3f});' if kind == "push" else ""


# ---------- phụ đề ----------
def caption_lines(beats, max_chars=42):
    out = []
    for b in beats:
        cur, ws = [], b["words"]
        for k, w in enumerate(ws):
            cur.append(w); txt = " ".join(x["text"] for x in cur); nxt = ws[k + 1]["text"] if k + 1 < len(ws) else None
            if nxt is None or re.search(r"[.?!…]$", w["text"]) or (re.search(r"[,:;]$", w["text"]) and len(txt) >= max_chars // 2) or len(txt) + 1 + len(nxt) > max_chars:
                out.append(cur); cur = []
    return out


def captions_html(beats, size, css):
    W, H = size; lines = caption_lines(beats, 42 if W > H else 22); body, js = [], []
    for i, g in enumerate(lines):
        s = max(0, g[0]["start"] - .06); e = g[-1]["end"] + .25
        if i + 1 < len(lines): e = min(e, lines[i + 1][0]["start"] - .06)
        body.append(f'<div id="cap{i}" class="cap" style="opacity:0"><span>{esc(" ".join(w["text"] for w in g))}</span></div>')
        js.append(f'tl.set("#cap{i}",{{opacity:1}},{s:.3f});tl.set("#cap{i}",{{opacity:0}},{max(e, s + .3):.3f});')
    return wrap("captions", "\n".join(body), "\n".join(js), size, css)


def wrap(sid, body, js, size, css):
    return f'''<template><style>{css}</style>
<div id="root" data-composition-id="{sid}" data-width="{size[0]}" data-height="{size[1]}">
{body}
</div>
<script>(function(){{const tl=gsap.timeline({{paused:true}});
{js}
window.__timelines["{sid}"]=tl;}})();</script></template>'''


BASE_CSS = "*{margin:0;padding:0;box-sizing:border-box}#root{position:absolute;inset:0}.a{position:absolute}.page{position:absolute;inset:0;overflow:hidden;background:var(--bg)}.cam{position:absolute;inset:0}\n"


def build(pd, scenes, size, burn):
    """pd: episodes/<tập>/_build/<pack>. Ghi compositions/*.html, index.html, cues.json, waive.json"""
    pd = Path(pd); W, H = size; beats = json.loads((pd / "beats.json").read_text()); tm = json.loads((pd / "timing.json").read_text()); tb, total = tm["beats"], tm["duration"]
    css = BASE_CSS + (config.REPO / "channel/style.css").read_text(encoding="utf-8")
    (pd / "compositions").mkdir(exist_ok=True); [f.unlink() for f in (pd / "compositions").glob("*.html")]
    recs, cues, waive, enters = [], [], {}, []
    missing = [b["id"] for b in beats if b["id"] not in scenes]
    if missing: raise SystemExit(f"chưa viết cảnh cho: {', '.join(missing)}")
    for i, (b, t) in enumerate(zip(beats, tb)):
        st = 0.0 if i == 0 else round(t["start"] - PRE, 3); en = total if i == len(tb) - 1 else round(tb[i + 1]["start"] - PRE + PRE + POST, 3)
        s = S(b, t, st, round(en - st, 3), size); scenes[b["id"]](s)
        kind = s.enter if i else "cut"; js = enter_js(b["id"], kind, W, H) + "\n" + "\n".join(s.js)
        if i: recs[-1]["js"] += "\n" + exit_js(recs[-1]["id"], kind, recs[-1]["dur"] - PRE - POST, W)
        recs.append({"id": b["id"], "html": "\n".join(s.html), "js": js, "start": st, "dur": s.dur}); enters.append({"beat": b["id"], "enter": kind})
        cues += [{**c, "t": round(st + c["t"], 3), "beat": b["id"]} for c in s.cues]; waive[b["id"]] = s.waive
    hosts = ""
    for k, r in enumerate(recs):
        body = f'<div id="{r["id"]}-page" class="page"><div id="{r["id"]}-cam" class="cam">\n{r["html"]}\n</div></div>'
        (pd / f'compositions/{r["id"]}.html').write_text(wrap(r["id"], body, r["js"], size, css), encoding="utf-8")
        hosts += (f'<div id="{r["id"]}" class="clip" data-composition-id="{r["id"]}" data-composition-src="compositions/{r["id"]}.html" data-start="{r["start"]}" data-duration="{r["dur"]}" '
                  f'data-track-index="1" data-track-kind="graphics" data-width="{W}" data-height="{H}" style="z-index:{10 + k}"></div>\n')
    if burn:
        (pd / "compositions/captions.html").write_text(captions_html(tb, size, css), encoding="utf-8")
        hosts += (f'<div id="captions" class="clip" data-composition-id="captions" data-composition-src="compositions/captions.html" data-start="0" data-duration="{total}" data-track-index="2" '
                  f'data-track-kind="captions" data-width="{W}" data-height="{H}" style="z-index:5000"></div>\n')
    (pd / "index.html").write_text(f'''<!doctype html><html lang="{config.LANG}"><head><meta charset="UTF-8"/><meta name="viewport" content="width={W}, height={H}"/><script src="assets/gsap.min.js"></script>
<style>{css}
html,body{{width:{W}px;height:{H}px;overflow:hidden;background:var(--bg)}}</style></head>
<body><div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="{W}" data-height="{H}" data-fps="{config.VIDEO["fps"]}">
{hosts}</div>
<script>window.__timelines=window.__timelines||{{}};window.__timelines["main"]=gsap.timeline({{paused:true}});</script></body></html>''', encoding="utf-8")
    for n, v in (("cues", sorted(cues, key=lambda c: c["t"])), ("waive", waive), ("enters", enters)): (pd / f"{n}.json").write_text(json.dumps(v, indent=1, ensure_ascii=False))
    return len(recs), len(cues)
