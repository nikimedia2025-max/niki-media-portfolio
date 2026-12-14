"""qa_graphic.py — lỗi đồ hoạ, đo hộp thật trong Chrome:
  LỖI  A  chữ tràn khỏi khung của nó           E  chữ trong SVG tràn khỏi hình
  LỖI  D  vật bị cắt ở mép khung hình          F  font chưa có file trong channel/fonts (render ra font khác)
  XEM  B  chữ đè lên vật                       C  hai vật đè nhau > 12%     → xem bằng mắt; có chủ đích thì s.ok("<id>") trong cảnh
Chạy qua `video.py check`, hoặc: .venv/bin/python pipeline/qa_graphic.py <pack_dir> [beat …]"""
import json, re, subprocess, sys, pathlib, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from qa_overlap import CHROME, harness as _h   # noqa

JS = r"""
<script>
window.__timelines = window.__timelines || {};
function qa(){
  const sid = SID, tl = window.__timelines[sid], out = [];
  const bad = new Set(), face = new Set([...document.fonts].filter(f => f.status !== 'error').map(f => f.family.replace(/["']/g, '').toLowerCase()));
  document.querySelectorAll('#' + sid + '-cam *').forEach(e => { if (![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return;
    const f = getComputedStyle(e).fontFamily.split(',')[0].trim().replace(/["']/g, ''); if (!face.has(f.toLowerCase())) bad.add(f); });
  const vis = el => { for (let e = el; e && e.nodeType === 1; e = e.parentElement) { const cs = getComputedStyle(e);
      if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) < 0.3) return false; } return true; };
  const top = el => { let e = el; while (e && !(e.id && e.id.startsWith(sid + '-') && e.parentElement && e.parentElement.id === sid + '-cam')) e = e.parentElement; return e; };
  const R = q => [Math.round(q.left), Math.round(q.top), Math.round(q.right), Math.round(q.bottom)];
  for (const t of TIMES) {
    tl.seek(t, false);
    const texts = [], panels = [], objs = [], svgt = [];
    const cam = document.getElementById(sid + '-cam');
    const w = document.createTreeWalker(cam, NodeFilter.SHOW_TEXT); let n;
    while ((n = w.nextNode())) {
      const pe = n.parentElement; if (!n.textContent.trim() || !vis(pe)) continue;
      const tp = top(pe); if (!tp) continue;
      const sv = pe.closest('svg');
      if (sv) { const q = pe.getBoundingClientRect(), s = sv.getBoundingClientRect(); if (q.width > 4) svgt.push({id: tp.id, txt: n.textContent.trim().slice(0, 24), r: R(q), s: R(s)}); continue; }
      const rg = document.createRange(); rg.selectNodeContents(n);
      const fs = parseFloat(getComputedStyle(pe).fontSize), k = pe.offsetWidth ? pe.getBoundingClientRect().width / pe.offsetWidth : 1;
      for (const q of rg.getClientRects()) { if (q.width < 3) continue; const c = (q.top + q.bottom) / 2, hh = .40 * fs * Math.abs(k);
        texts.push({id: tp.id, txt: n.textContent.trim().slice(0, 28), r: [Math.round(q.left), Math.round(Math.max(q.top, c - hh)), Math.round(q.right), Math.round(Math.min(q.bottom, c + hh))]}); }
    }
    cam.querySelectorAll('div,span').forEach(e => { if (!vis(e)) return; const cs = getComputedStyle(e);
      const bw = parseFloat(cs.borderTopWidth) || 0, bg = cs.backgroundColor;
      const solid = bg && bg !== 'rgba(0, 0, 0, 0)' && bg !== 'transparent';
      if (!((bw >= 3 && cs.borderTopStyle !== 'none') || e.classList.contains('card'))) return;
      const q = e.getBoundingClientRect(); if (q.width < 60 || q.height < 30 || q.width > 1900) return; const tp = top(e); if (!tp) return;
      panels.push({id: tp.id, r: R(q)}); });
    cam.querySelectorAll('svg,img,video').forEach(e => { if (!vis(e)) return; if (e.tagName === 'svg' && e.closest('svg') !== e && e.parentElement.closest('svg')) return;
      const tp = top(e); if (!tp) return; let q = e.getBoundingClientRect();
      if (e.tagName === 'svg') { let a = [1e9, 1e9, -1e9, -1e9]; e.querySelectorAll('path,rect,circle,ellipse,polygon').forEach(c => { const b = c.getBoundingClientRect(); if (b.width < 1 && b.height < 1) return;
          a = [Math.min(a[0], b.left), Math.min(a[1], b.top), Math.max(a[2], b.right), Math.max(a[3], b.bottom)]; }); if (a[2] > a[0]) q = {left: a[0], top: a[1], right: a[2], bottom: a[3], width: a[2] - a[0], height: a[3] - a[1]}; }
      if (q.width < 30 || q.height < 30) return;
      objs.push({id: tp.id, r: R(q), pen: !!e.closest('.stroke') || (e.getAttribute('class') || '').includes('stroke') || !!e.querySelector('[stroke-dasharray]')}); });
    out.push({t, texts, panels, objs, svgt, bad: [...bad]});
  }
  document.getElementById('qa-out').textContent = JSON.stringify(out);
}
document.fonts.ready.then(() => setTimeout(() => { try { qa(); } catch (e) { document.getElementById('qa-out').textContent = 'ERR ' + e.message; } }, 300));
</script>"""


def harness(comp_html, sid, times, assets_rel):
    m = re.search(r"<template>(.*)</template>", comp_html, re.S)
    return (f'<!doctype html><html><head><meta charset="utf-8"><base href="{assets_rel}"><script src="assets/gsap.min.js"></script><script>window.__timelines = {{}};</script>'
            f'<style>html,body{{margin:0;width:{FW}px;height:{FH}px;overflow:hidden;position:relative}}</style></head><body>{m.group(1)}<pre id="qa-out" style="display:none"></pre>'
            + JS.replace("SID", json.dumps(sid)).replace("TIMES", json.dumps(times)) + "</body></html>")


UNSTYLED = "CHUA-CO-PHONG-CACH"      # style.css còn là khung trắng đen: chưa bắt lỗi font


def inter(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0]); h = min(a[3], b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0


def area(a): return max(1, (a[2] - a[0]) * (a[3] - a[1]))
def inside(a, b, tol=6): return a[0] >= b[0] - tol and a[1] >= b[1] - tol and a[2] <= b[2] + tol and a[3] <= b[3] + tol



FW, FH = 1920, 1080   # khung của pack đang kiểm; check() đọc từ index.html


def _frame(pack):
    global FW, FH
    m = re.search(r'data-width="(\d+)" data-height="(\d+)"', (pack / "index.html").read_text())
    if m: FW, FH = int(m.group(1)), int(m.group(2))

def check(pack, beats=None):
    pack = pathlib.Path(pack).resolve(); _frame(pack)
    tm = json.loads((pack / "timing.json").read_text()); bs = tm["beats"]
    waive = json.loads((pack / "waive.json").read_text()) if (pack / "waive.json").exists() else {}
    errs, looks = [], []
    for i, b in enumerate(bs):
        if beats and b["id"] not in beats: continue
        st = 0 if i == 0 else b["start"] - 0.3
        en = (bs[i + 1]["start"] + 0.3) if i + 1 < len(bs) else tm["duration"]
        dur = en - st
        times = [round(0.7 + x * 0.5, 2) for x in range(int(max(1, (dur - 1.3) / 0.5)) + 1)]
        html = (pack / "compositions" / f"{b['id']}.html").read_text()
        with tempfile.NamedTemporaryFile("w", suffix=".html", dir=pack, delete=False) as f:
            f.write(harness(html, b["id"], times, pack.as_uri() + "/")); hp = pathlib.Path(f.name)
        try:
            dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--allow-file-access-from-files", f"--window-size={FW},{FH}", "--virtual-time-budget=8000", "--dump-dom", hp.as_uri()],
                                 capture_output=True, text=True, timeout=180).stdout
        finally:
            hp.unlink()
        mm = re.search(r'<pre id="qa-out"[^>]*>(.*?)</pre>', dom, re.S)
        if not mm or not mm.group(1).strip() or mm.group(1).startswith("ERR"):
            errs.append((b["id"], None, "không đo được: " + (mm.group(1)[:80] if mm else ""))); continue
        data = json.loads(mm.group(1).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"'))
        wv = waive.get(b["id"], [])
        cnt, first = {}, {}
        sid = b["id"] + "-"
        short = lambda x: x.replace(sid, "")

        def hit(kind, key, t, msg):
            cnt[(kind, key)] = cnt.get((kind, key), 0) + 1; first.setdefault((kind, key), (t, msg))
        for f in ([] if UNSTYLED in html else data[0]["bad"]): errs.append((b["id"], 0, f'[F] font "{f}" chưa có file (bản render sẽ ra font khác) → bỏ file vào channel/fonts/, khai báo @font-face trong channel/style.css'))
        for fr in data:
            T, P, O = fr["texts"], fr["panels"], fr["objs"]
            for x in T:
                for p in P:                                    # A: chữ cắt ngang viền thẻ
                    ia = inter(x["r"], p["r"])
                    if ia > .12 * area(x["r"]) and not inside(x["r"], p["r"]):
                        hit("A", (x["id"], p["id"]), fr["t"], f'chữ "{x["txt"]}" TRÀN khỏi thẻ {short(p["id"])} (chữ x {x["r"][0]}–{x["r"][2]}, thẻ x {p["r"][0]}–{p["r"][2]}; chữ y {x["r"][1]}–{x["r"][3]}, thẻ y {p["r"][1]}–{p["r"][3]})')
                own = [p for p in P if p["id"] == x["id"] and inside(x["r"], p["r"])]
                for o in O:                                    # B: chữ đè vật
                    if o["id"] == x["id"] or o["pen"]: continue
                    ia = inter(x["r"], o["r"])
                    if ia > .10 * area(x["r"]):
                        hit("B", (x["id"], o["id"]), fr["t"], f'chữ "{x["txt"]}" ({short(x["id"])}) đè vật {short(o["id"])}' + (" [chữ nằm trong thẻ riêng]" if own else ""))
            for x in fr["svgt"]:                               # E: chữ trong hình vẽ tràn khỏi hình
                if not inside(x["r"], x["s"], 4):
                    hit("E", (x["id"], x["txt"]), fr["t"], f'chữ trong hình "{x["txt"]}" ({short(x["id"])}) tràn khỏi hình (chữ x {x["r"][0]}–{x["r"][2]}, hình x {x["s"][0]}–{x["s"][2]})')
            for k, a in enumerate(O):
                if not a["pen"] and (a["r"][2] < FW - 20 or a["r"][0] > 20) and (a["r"][0] < -24 or a["r"][2] > FW + 24 or a["r"][1] < -24 or a["r"][3] > FH + 24) and inter(a["r"], [0, 0, FW, FH]) > .15 * area(a["r"]):
                    hit("D", (a["id"],), fr["t"], f'vật {short(a["id"])} bị cắt ở mép khung ({a["r"]})')
                for c in O[k + 1:]:                            # C: vật đè vật
                    if a["id"] == c["id"] or a["pen"] or c["pen"]: continue
                    if inter(a["r"], [0, 0, FW, FH]) < 1 or inter(c["r"], [0, 0, FW, FH]) < 1: continue   # vật đang ở ngoài khung
                    ia = inter(a["r"], c["r"])
                    if ia > .12 * min(area(a["r"]), area(c["r"])):
                        hit("C", tuple(sorted((a["id"], c["id"]))), fr["t"], f'vật {short(a["id"])} đè vật {short(c["id"])} ({100 * ia / min(area(a["r"]), area(c["r"])):.0f}% vật nhỏ)')
        need = max(2, int(len(data) * .25))                    # chỉ tính thứ tồn tại lâu (không phải lúc vật đang bay qua)
        for (kind, key), n in cnt.items():
            if n < (2 if kind in "AE" else need): continue
            t, msg = first[(kind, key)]
            tag = "+".join(short(k) for k in key if isinstance(k, str) and k.startswith(sid)) or str(key[-1])
            parts = tag.split("+")
            if any(w == tag or w in parts or (w.endswith("*") and any(re.fullmatch(re.escape(w[:-1]) + r"\d*", q) for q in parts)) for w in wv): continue
            if "zone" in waive.get(b["id"], []) and kind == "D": continue
            (errs if kind in "AED" else looks).append((b["id"], t, f"[{kind}] {msg}  ·  có chủ đích: s.ok(\"{tag}\")"))
    return errs, looks


if __name__ == "__main__":
    e, l = check(sys.argv[1], set(sys.argv[2:]) or None)
    for bid, t, msg in e: print(f"LỖI {bid} @{t}s: {msg}")
    for bid, t, msg in l: print(f"XEM {bid} @{t}s: {msg}")
    print("qa-graphic: OK" if not e and not l else f"qa-graphic: {len(e)} lỗi, {len(l)} chỗ cần xem")
    sys.exit(1 if e or l else 0)
