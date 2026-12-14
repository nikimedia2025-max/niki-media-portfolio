"""qa_overlap.py — chữ đè chữ, chữ đè ảnh/video, chữ ra ngoài vùng an toàn. Đo hộp thật trong Chrome ở nhiều thời điểm.
Chạy qua `video.py check`, hoặc: .venv/bin/python pipeline/qa_overlap.py <pack_dir> [beat …]   (mã thoát 1 nếu có lỗi)"""
import json, re, subprocess, sys, pathlib, tempfile

import sys as _s; _s.path.insert(0, str(pathlib.Path(__file__).parent / "lib"))
import config; CHROME = config.find_chrome()
GAP = 12

JS = r"""
<script>
window.__timelines = window.__timelines || {};
function qa(){
  document.getElementById('qa-out').textContent = 'started';
  const sid = SID, tl = window.__timelines[sid], out = [];
  const vis = el => { for (let e = el; e && e.nodeType === 1; e = e.parentElement) { const cs = getComputedStyle(e);
      if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) < 0.15) return false; } return true; };
  const blockOf = n => { let e = n.parentElement; while (e && !(e.id && e.id.startsWith(sid + '-'))) e = e.parentElement; return e ? e.id : '?'; };
  for (const t of TIMES) {
    tl.seek(t, false);
    const items = [];
    const w = document.createTreeWalker(document.getElementById('root'), NodeFilter.SHOW_TEXT);
    let n; const byBlock = {};
    while ((n = w.nextNode())) {
      if (!n.textContent.trim() || !vis(n.parentElement)) continue;
      if (n.parentElement.closest('svg')) continue;           // chữ trong SVG là một phần của vật
      const card = n.parentElement.closest('.card');   // chữ trong khung: đo cả khung
      const pe = n.parentElement, fs = parseFloat(getComputedStyle(pe).fontSize), k = pe.offsetWidth ? pe.getBoundingClientRect().width / pe.offsetWidth : 1;
      const ink = q => { const c = (q.top + q.bottom) / 2, hh = 0.40 * fs * Math.abs(k);   // chiều cao nét chữ hoa (bỏ khoảng trống line-height)
        return {left: q.left, right: q.right, top: Math.max(q.top, c - hh), bottom: Math.min(q.bottom, c + hh), width: q.width}; };
      const rects = card ? [card.getBoundingClientRect()] : (() => { const r = document.createRange(); r.selectNodeContents(n); return [...r.getClientRects()].map(ink); })();
      for (const q of rects) { if (q.width < 2) continue;
        const b = card ? (card.id || blockOf(n)) : blockOf(n); (byBlock[b] = byBlock[b] || []).push([q.left, q.top, q.right, q.bottom, n.textContent.trim().slice(0, 30)]); }
    }
    for (const [b, rs] of Object.entries(byBlock)) items.push({kind: 'text', id: b, boxes: rs});
    document.querySelectorAll('img,video').forEach(im => { if (!vis(im)) return; const q = im.getBoundingClientRect();
      if (q.width > 40) items.push({kind: 'media', id: blockOf(im), boxes: [[q.left, q.top, q.right, q.bottom, im.getAttribute('src').split('/').pop()]]}); });
    out.push({t, items});
  }
  document.getElementById('qa-out').textContent = JSON.stringify(out);
}
document.fonts.ready.then(() => setTimeout(() => { try { qa(); } catch (e) { document.getElementById('qa-out').textContent = 'ERR ' + e.message; } }, 300));
</script>"""


def harness(comp_html, sid, times, assets_rel):
    m = re.search(r"<template>(.*)</template>", comp_html, re.S)
    body = m.group(1)
    return (f'<!doctype html><html><head><meta charset="utf-8"><base href="{assets_rel}">'
            f'<script src="assets/gsap.min.js"></script><script>window.__timelines = {{}};</script>'
            f'<style>html,body{{margin:0;width:{FW}px;height:{FH}px;overflow:hidden;position:relative}}</style></head>'
            f'<body>{body}<pre id="qa-out" style="display:none"></pre>'
            + JS.replace("SID", json.dumps(sid)).replace("TIMES", json.dumps(times)) + "</body></html>")


def overlap(a, b, gap=0):
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


def out_of_safe(bb):
    x0, y0, x1, y1 = config.safe_box(FW, FH)
    return bb[0] < x0 or bb[2] > x1 or bb[1] < y0 or bb[3] > y1 or (FH > FW and bb[2] > 900 and bb[3] > 1030)   # khung dọc: tránh cột nút bên phải


def _persist(hits, key, t, step=0.25):
    ts = hits.setdefault(key, [])
    if not ts or ts[-1] != t:
        ts.append(t)
    return len(ts) >= 2 and abs(ts[-1] - ts[-2] - step) < 1e-6   # ≥2 mốc liền nhau (bỏ khoảnh khắc vật đang bay qua)



FW, FH = 1920, 1080   # khung của pack đang kiểm; check() đọc từ index.html


def _frame(pack):
    global FW, FH
    m = re.search(r'data-width="(\d+)" data-height="(\d+)"', (pack / "index.html").read_text())
    if m: FW, FH = int(m.group(1)), int(m.group(2))

def check(pack, beats=None):
    pack = pathlib.Path(pack).resolve(); _frame(pack)
    tm = json.loads((pack / "timing.json").read_text())
    bs = tm["beats"]
    issues = []
    for i, b in enumerate(bs):
        if beats and b["id"] not in beats:
            continue
        st = 0 if i == 0 else b["start"] - 0.3
        en = (bs[i + 1]["start"] - 0.3 + 0.6) if i + 1 < len(bs) else tm["duration"]
        dur = en - st
        times = [round(x * 0.25, 2) for x in range(2, int((dur - 0.45) / 0.25))]   # bỏ lúc chuyển cảnh
        html = (pack / "compositions" / f"{b['id']}.html").read_text()
        with tempfile.NamedTemporaryFile("w", suffix=".html", dir=pack, delete=False) as f:
            f.write(harness(html, b["id"], times, pack.as_uri() + "/"))
            hp = pathlib.Path(f.name)
        try:
            dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--allow-file-access-from-files", f"--window-size={FW},{FH}",
                                  "--virtual-time-budget=8000", "--dump-dom", hp.as_uri()], capture_output=True, text=True, timeout=120).stdout
        finally:
            hp.unlink()
        mm = re.search(r'<pre id="qa-out"[^>]*>(.*?)</pre>', dom, re.S)
        if not mm or not mm.group(1).strip():
            issues.append((b["id"], None, "không đo được (cảnh không chạy)")); continue
        data = json.loads(mm.group(1).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"'))
        seen, hits = set(), {}
        waive = json.loads((pack / "waive.json").read_text()).get(b["id"], []) if (pack / "waive.json").exists() else []
        for fr in data:
            T = [x for x in fr["items"] if x["kind"] == "text"]
            O = [x for x in fr["items"] if x["kind"] != "text"]
            for k, a in enumerate(T):
                for bb in a["boxes"]:
                    if "zone" not in waive and a["id"].replace(b["id"] + "-", "") not in waive and out_of_safe(bb):
                        key = ("safe", a["id"])
                        if _persist(hits, key, fr["t"]) and key not in seen: seen.add(key); issues.append((b["id"], fr["t"], f'chữ "{bb[4]}" ra ngoài vùng an toàn (x {bb[0]:.0f}–{bb[2]:.0f}, y {bb[1]:.0f}–{bb[3]:.0f})'))
                me = a["id"].replace(b["id"] + "-", "")
                if me in waive: continue
                for c in T[k + 1:]:
                    if c["id"].replace(b["id"] + "-", "") in waive: continue
                    if any(overlap(p, q, GAP) for p in a["boxes"] for q in c["boxes"]):
                        key = ("tt",) + tuple(sorted((a["id"], c["id"])))
                        if _persist(hits, key, fr["t"]) and key not in seen: seen.add(key); issues.append((b["id"], fr["t"], f'chữ chồng chữ: "{a["boxes"][0][4]}" × "{c["boxes"][0][4]}"'))
                for o in O:
                    if any(overlap(p, q, 2) for p in a["boxes"] for q in o["boxes"]):
                        key = ("to", a["id"], o["id"])
                        if _persist(hits, key, fr["t"]) and key not in seen:
                            seen.add(key)
                            what = f'ảnh/video {o["boxes"][0][4]}'
                            issues.append((b["id"], fr["t"], f'chữ "{a["boxes"][0][4]}" đè/bị đè bởi {what}'))
    return issues


if __name__ == "__main__":
    iss = check(sys.argv[1], set(sys.argv[2:]) or None)
    for bid, t, msg in iss:
        print(f"{bid} @{t}s: {msg}" if t is not None else f"{bid}: {msg}")
    print("qa-overlap: OK" if not iss else f"qa-overlap: {len(iss)} lỗi")
    sys.exit(1 if iss else 0)
