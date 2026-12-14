#!/usr/bin/env python3
"""video.py — dựng một tập video từ kịch bản. Chạy bằng .venv/bin/python pipeline/video.py <lệnh> <tập> [pack]

  new <mã> <slug> "<tiêu đề>" [Short]   tạo thư mục tập
  script <mã>          đọc script.md, đánh số beat, ước thời lượng
  voice  <mã> [pack]   ghép giọng + đo mốc từng chữ
  build  <mã> [pack]   sinh cảnh HTML từ scenes_pX.py
  check  <mã> [pack]   kiểm lỗi đồ hoạ (PHẢI sạch mới render được)
  sheet  <mã> [pack]   ảnh duyệt: mỗi beat 3 thời điểm + lời đọc + vùng an toàn
  draft  <mã> [pack]   = build + check + sheet
  render <mã> [pack]   render hình
  master <mã>          ghép pack + giọng + tiếng động + nhạc → final/, rồi tự kiểm file cuối
"""
import hashlib, importlib.util, json, os, re, shutil, subprocess, sys, textwrap
from pathlib import Path

PIPE = Path(__file__).resolve().parent; REPO = PIPE.parent
sys.path[:0] = [str(PIPE / "lib"), str(PIPE)]
if os.name != "nt": os.environ["PATH"] = os.pathsep.join(["/opt/homebrew/bin", "/usr/local/bin", os.environ.get("PATH", "")])
import config
HF = ["npx", "-y", "hyperframes@0.8.191"]
os.environ.setdefault("PRODUCER_FORCE_SCREENSHOT", "true")      # cách chụp khung chậm hơn nhưng ổn định trên mọi bản Chrome
os.environ.setdefault("HYPERFRAMES_NO_TELEMETRY", "1"); os.environ.setdefault("DO_NOT_TRACK", "1")
if config.find_chrome(): os.environ.setdefault("HYPERFRAMES_BROWSER_PATH", config.find_chrome())


def run(cmd, **k): return subprocess.run([str(c) for c in cmd], check=True, **k)
def hf(log, *a, cwd=None):
    """gọi HyperFrames, nhật ký ghi ra file, chỉ in khi hỏng"""
    r = subprocess.run([str(c) for c in (*HF, *a)], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace"); Path(log).write_text(r.stdout + r.stderr, encoding="utf-8")
    if r.returncode: sys.exit("HyperFrames báo lỗi:\n" + "\n".join((r.stdout + r.stderr).strip().splitlines()[-12:]) + f"\n(nhật ký: {log})")


def ff(*a): run(["ffmpeg", "-y", "-v", "error", *a])
def load(p, d=None): return json.loads(Path(p).read_text(encoding="utf-8")) if Path(p).exists() else d
def save(p, v): Path(p).write_text(json.dumps(v, indent=1, ensure_ascii=False), encoding="utf-8")
def dur(f): return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]))


def ep_dir(code):
    d = [x for x in sorted((REPO / "episodes").glob(f"{code}-*")) if x.is_dir()]
    if not d: sys.exit(f"không thấy episodes/{code}-…  → video.py new {code} <slug> \"<tiêu đề>\"")
    return d[0]


def packs(ed, only=None):
    out = list(dict.fromkeys(b["pack"] for b in (load(ed / "episode.json") or {}).get("beats", [])))
    if not out: sys.exit("chưa có beat nào → viết script.md rồi chạy: video.py script")
    if only and only not in out: sys.exit(f"không có pack {only}; đang có: {', '.join(out)}")
    return [only] if only else out


def burn(ep): return ep.get("burn_subs", ep.get("format") == "Short" or bool(config.VIDEO.get("burn_subs")))


# ---------- tập mới, kịch bản ----------
def cmd_new(code, slug="tap-moi", title="", fmt="Long"):
    if list((REPO / "episodes").glob(f"{code}-*")): sys.exit(f"{code} đã có")
    ed = REPO / "episodes" / f"{code}-{slug}"
    for d in ("voice", "media", "review", "final"): (ed / d).mkdir(parents=True)
    T = REPO / "setup/templates/episode"
    for f in T.iterdir(): (ed / f.name).write_text(f.read_text(encoding="utf-8").replace("{{CODE}}", code).replace("{{TITLE}}", title or slug), encoding="utf-8")
    save(ed / "episode.json", {"id": code, "title": title or slug, "format": fmt, "music": "", "beats": []}); print(ed)


def cmd_script(code):
    ed = ep_dir(code); md = ed / "script.md"; lines = md.read_text(encoding="utf-8").splitlines(); n, beats, cur = {}, [], None
    for i, l in enumerate(lines):
        m = re.match(r"^### p(\d+)(?:b\w*)?(?:\s*·\s*([\d.]+))?\s*$", l)
        if m:
            p = int(m[1]); n[p] = n.get(p, 0) + 1; hold = float(m[2] or 0); cur = {"id": f"p{p}b{n[p]:02d}", "pack": f"p{p}", "hold": hold, "say": ""}
            lines[i] = f'### {cur["id"]} · {hold:g}'; beats.append(cur)
        elif l.startswith("#"): cur = None
        elif cur and l.startswith("> "): cur["say"] = (cur["say"] + " " + l[2:].strip()).strip()
        elif cur and l.lower().startswith("đọc:"): cur["vo"] = l.split(":", 1)[1].strip()
        elif cur and l.lower().startswith("hình:"): cur["visual"] = l.split(":", 1)[1].strip()
    md.write_text("\n".join(lines) + "\n", encoding="utf-8"); ep = load(ed / "episode.json"); ep["beats"] = beats; save(ed / "episode.json", ep)
    w = sum(len(b["say"].split()) for b in beats); print(f"{len(beats)} beat, {w} từ, khoảng {w / float(config.VOICE.get('wpm', 160)) * 60 + sum(b['hold'] for b in beats):.0f} giây")
    for b in beats:
        if not b["say"]: print(f'  ⚠ {b["id"]} chưa có lời (dòng "> …")')
        if not b.get("visual"): print(f'  ⚠ {b["id"]} chưa ghi trên hình có gì (dòng "Hình: …")')


def pack_dir(ed, p):
    pd = ed / "_build" / p; (pd / "assets").mkdir(parents=True, exist_ok=True)
    save(pd / "beats.json", [b for b in load(ed / "episode.json")["beats"] if b["pack"] == p])
    for name, src in (("gsap.min.js", PIPE / "vendor/gsap.min.js"), ("fonts", REPO / "channel/fonts"), ("media", ed / "media")):
        dst = pd / "assets" / name
        if dst.is_symlink() or dst.is_file(): dst.unlink()
        elif dst.is_dir(): shutil.rmtree(dst)
        if not src.exists(): continue
        try: dst.symlink_to(src)
        except OSError: (shutil.copytree if src.is_dir() else shutil.copy)(src, dst)      # Windows không có quyền tạo liên kết
    return pd


def cmd_voice(code, only=None):
    ed = ep_dir(code); import voice
    for p in packs(ed, only): voice.main(pack_dir(ed, p), ed / "voice")


# ---------- dựng, kiểm ----------
def cmd_build(code, only=None):
    ed = ep_dir(code); import scene; ep = load(ed / "episode.json")
    for p in packs(ed, only):
        pd = pack_dir(ed, p)
        if not (pd / "timing.json").exists(): sys.exit(f"{p}: chưa có giọng → video.py voice {code} {p}")
        if [b["say"].split() for b in load(pd / "beats.json")] != [[w["text"] for w in b["words"]] for b in load(pd / "timing.json")["beats"]]: sys.exit(f"{p}: kịch bản đã đổi sau khi ghép giọng → chạy lại voice")
        f = ed / f"scenes_{p}.py"
        if not f.exists(): sys.exit(f"chưa có {f.name}")
        spec = importlib.util.spec_from_file_location(f"scenes_{p}", f); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        n, c = scene.build(pd, m.SCENES, config.frame(ep.get("format")), burn(ep))
        miss = sorted({s for h in (pd / "compositions").glob("*.html") for s in re.findall(r'src="(assets/media/[^"]+)"', h.read_text(encoding="utf-8")) if not (pd / s).exists()})
        if miss: sys.exit(f"{p}: thiếu file tư liệu: {', '.join(miss)}")
        print(f"{p}: {n} cảnh, {c} tiếng động")


def stamp(pd):
    h = hashlib.sha1()
    for f in [pd / "index.html", pd / "timing.json", pd / "waive.json", *sorted((pd / "compositions").glob("*.html"))]: h.update(f.read_bytes())
    return h.hexdigest()


def cmd_check(code, only=None):
    ed = ep_dir(code); import qa_graphic, qa_overlap; bad = 0
    if not config.find_chrome(): sys.exit("không thấy Chrome (đặt biến CHROME_PATH)")
    for p in packs(ed, only):
        pd = ed / "_build" / p; e, look = qa_graphic.check(pd); o = qa_overlap.check(pd)
        for tag, items in (("LỖI", e + o), ("XEM", look)):
            for bid, t, msg in items: print(f"{tag} {bid}" + (f" @{t}s" if t is not None else "") + f": {msg}")
        n = len(e) + len(o) + len(look); bad += n; print(f"{p}: " + ("sạch" if not n else f"{n} chỗ phải xử lý"))
        if n: (pd / "checked").unlink(missing_ok=True)
        else: (pd / "checked").write_text(stamp(pd))
    return bad


def cmd_sheet(code, only=None):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    ed = ep_dir(code); W, H = config.frame(load(ed / "episode.json").get("format")); (ed / "review").mkdir(exist_ok=True)
    for p in packs(ed, only):
        pd = ed / "_build" / p; tm = load(pd / "timing.json"); bs = tm["beats"]; plan = []
        for i, b in enumerate(bs):
            s = 0 if i == 0 else b["start"] - .3; e = bs[i + 1]["start"] - .36 if i + 1 < len(bs) else tm["duration"] - .15
            plan.append((b, [round(x, 2) for x in (min(s + .7, e), (s + .7 + e) / 2, e)]))
        snap = pd / "snap"; shutil.rmtree(snap, ignore_errors=True)
        hf(pd / "snapshot.log", "snapshot", pd, "--at", ",".join(f"{t:g}" for t in sorted({t for _, ts in plan for t in ts})), "--no-end", "--keep", "-o", snap)
        th = 620 if H > W else 360; tw = th * W // H; im = Image.new("RGB", (3 * (tw + 10) + 430, len(plan) * (th + 14) + 10), "#e8e8e8"); d = ImageDraw.Draw(im); F = ImageFont.load_default(size=19); warn = []
        for r, (b, ts) in enumerate(plan):
            y = 10 + r * (th + 14); ar = []
            for k, t in enumerate(ts):
                full = Image.open(snap / f"at-{t:g}s.png").convert("RGB"); small = full.resize((tw, th)); a = np.asarray(small).astype(int); ar.append(a)
                if a.std(axis=(0, 1)).max() < 2: warn.append(f'{b["id"]} @{t}s khung trống')
                dr = ImageDraw.Draw(small); x0, y0, x1, y1 = config.safe_box(W, H); dr.rectangle([x0 * tw / W, y0 * th / H, x1 * tw / W, y1 * th / H], outline="#ff00aa")
                im.paste(small, (10 + k * (tw + 10), y)); d.text((14 + k * (tw + 10), y + 4), f"{t}s", fill="#ff00aa", font=F)
            if ts[2] - ts[1] > 4 and np.abs(ar[1] - ar[2]).mean() < .3: warn.append(f'{b["id"]} đứng yên từ {ts[1]}s đến {ts[2]}s')
            d.multiline_text((3 * (tw + 10) + 14, y + 4), b["id"] + "\n" + "\n".join(textwrap.wrap(" ".join(w["text"] for w in b["words"]), 40)[:14]), fill="#111", font=F)
        out = ed / "review" / f"{p}-sheet.png"; im.save(out); print(out); [print("  ⚠", w) for w in warn]


def cmd_draft(code, only=None):
    cmd_build(code, only); n = cmd_check(code, only); cmd_sheet(code, only); return n


# ---------- render, master ----------
def cmd_render(code, only=None):
    ed = ep_dir(code); out = ed / "_build/renders"; out.mkdir(parents=True, exist_ok=True)
    for p in packs(ed, only):
        pd = ed / "_build" / p; c = pd / "checked"
        if not c.exists() or c.read_text() != stamp(pd): sys.exit(f"{p}: bản này chưa qua kiểm lỗi → video.py check {code} {p}")
        hf(out / f"{p}.log", "render", "--fps", config.VIDEO["fps"], "-o", out / f"{p}.mp4", cwd=pd); (out / f"{p}.hash").write_text(stamp(pd)); print(out / f"{p}.mp4")


def sfx_inputs(pd, t0):
    """tiếng động: sfx/<tên>/*.wav|mp3 do chủ kênh bỏ vào; không lặp một file hai lần liền"""
    last, out, miss = {}, [], set()
    for i, c in enumerate(load(pd / "cues.json", [])):
        pool = sorted(f for f in (REPO / "sfx" / c["kind"]).glob("*") if f.suffix.lower() in (".wav", ".mp3", ".aiff", ".m4a", ".flac"))
        if not pool: miss.add(c["kind"]); continue
        pool = [f for f in pool if f != last.get(c["kind"])] or pool; f = pool[(i * 7) % len(pool)]; last[c["kind"]] = f
        out.append((f, t0 + c["t"], config.SFX_DB.get(c["kind"], -16) + c.get("db", 0)))
    return out, miss


def srt_time(x): ms = int(round(x * 1000)); return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def cmd_master(code):
    import scene
    ed = ep_dir(code); B = ed / "_build/renders"; ep = load(ed / "episode.json"); ps = packs(ed); (ed / "final").mkdir(exist_ok=True)
    for p in ps:
        if not (B / f"{p}.hash").exists() or (B / f"{p}.hash").read_text() != stamp(ed / "_build" / p): sys.exit(f"{p}: chưa render bản mới nhất → video.py render {code} {p}")
    durs = [dur(B / f"{p}.mp4") for p in ps]; off = [sum(durs[:i]) for i in range(len(ps))]; total = sum(durs)
    (B / "list.txt").write_text("".join(f"file '{p}.mp4'\n" for p in ps)); ff("-f", "concat", "-safe", "0", "-i", B / "list.txt", "-c", "copy", B / "full.mp4")
    ins, fc, vo, fx, miss = [], [], [], [], set(); k = 0; st = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
    for p, t in zip(ps, off):
        pd = ed / "_build" / p; ins += ["-i", pd / "assets/voice.wav"]; fc.append(f"[{k}:a]{st},adelay={t * 1000:.0f}:all=1[v{k}]"); vo.append(f"[v{k}]"); k += 1
        s, m = sfx_inputs(pd, t); miss |= m
        for f, at, db in s: ins += ["-i", f]; fc.append(f"[{k}:a]{st},volume={db}dB,adelay={at * 1000:.0f}:all=1[x{k}]"); fx.append(f"[x{k}]"); k += 1
    fc.append("".join(vo) + f"amix=inputs={len(vo)}:normalize=0,apad=whole_dur={total:.3f},asplit=2[vo][key]"); bus = ["[vo]", *fx]; music = ep.get("music")
    if music:
        mf = REPO / "music" / music
        if not mf.exists(): sys.exit(f"không thấy music/{music}")
        md = dur(mf); n = 1 if md >= total else int(total // max(md - 3, 1)) + 1; first = k
        for _ in range(n): ins += ["-i", mf]; fc.append(f"[{k}:a]{st}[m{k}]"); k += 1
        cur = f"[m{first}]"
        for j in range(first + 1, k): fc.append(f"{cur}[m{j}]acrossfade=d=3[c{j}]"); cur = f"[c{j}]"      # nối vòng nhạc không hở
        fc.append(f"{cur}atrim=0:{total:.3f},afade=t=in:d=0.6,afade=t=out:st={max(0, total - 2):.3f}:d=2,volume={config.VIDEO.get('music_db', -14)}dB[mus]")
        fc.append("[mus][key]sidechaincompress=threshold=0.015:ratio=6:attack=30:release=450[duck]"); bus.append("[duck]")
    else: fc.append("[key]anullsink")
    I = config.VIDEO["lufs_short" if ep.get("format") == "Short" else "lufs"]
    fc.append("".join(bus) + f"amix=inputs={len(bus)}:normalize=0,atrim=0:{total:.3f}[raw]"); silent = config.VOICE["mode"] == "none" and not music and not fx
    ff(*ins, "-filter_complex", ";".join(fc), "-map", "[raw]", "-ar", "48000", "-c:a", "pcm_f32le", B / "raw.wav")
    af = "anull"
    if not silent:      # chuẩn hoá hai lượt: đo rồi mới chỉnh
        m = json.loads(re.search(r"\{[^{}]*\}", subprocess.run(["ffmpeg", "-i", str(B / "raw.wav"), "-af", f"loudnorm=I={I}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr[-3000:])[0])
        af = f"loudnorm=I={I}:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']},aresample=48000"
    out = ed / f"final/{code}-video.mp4"
    ff("-i", B / "full.mp4", "-i", B / "raw.wav", "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p", "-af", af, "-ar", "48000", "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", out)
    n, rows = 1, []
    for p, t in zip(ps, off):
        L = scene.caption_lines(load(ed / "_build" / p / "timing.json")["beats"])
        for i, g in enumerate(L):
            e = g[-1]["end"] + .2; e = min(e, L[i + 1][0]["start"]) if i + 1 < len(L) else e
            rows.append(f'{n}\n{srt_time(t + g[0]["start"])} --> {srt_time(t + e)}\n{" ".join(w["text"] for w in g)}\n'); n += 1
    (ed / f"final/{code}.srt").write_text("\n".join(rows), encoding="utf-8")
    if miss: print(f"⚠ chưa có tiếng động cho: {', '.join(sorted(miss))} → bỏ file vào sfx/<tên>/ (video vẫn xuất, thiếu các tiếng này)")
    print(out); final_check(out, total, None if silent else I)


def final_check(f, total, I):
    """đo lại chính file sẽ đăng"""
    log = subprocess.run(["ffmpeg", "-i", str(f), "-vf", "blackdetect=d=0.4:pix_th=0.03,freezedetect=n=-65dB:d=5", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr; w = []
    v = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration,width,height,r_frame_rate", "-of", "json", str(f)]))["streams"]; vd, ad = (float(next(s for s in v if s["codec_type"] == t)["duration"]) for t in ("video", "audio"))
    if abs(vd - ad) > .1: w.append(f"hình {vd:.2f}s và tiếng {ad:.2f}s lệch nhau")
    if abs(vd - total) > .2: w.append(f"dài {vd:.2f}s, đáng ra {total:.2f}s")
    w += [f"khung đen từ {a}s đến {b}s" for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)]
    w += [f"hình đứng yên từ {float(a):.1f}s" for a in re.findall(r"freeze_start: ([\d.]+)", log)]
    lu, pk = float(re.findall(r"I:\s+(-?[\d.]+|-inf|nan) LUFS", log)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", log)[-1])
    if I is not None and abs(lu - I) > 1.2: w.append(f"âm lượng {lu} LUFS, mục tiêu {I}")
    if pk > -.9: w.append(f"đỉnh tiếng {pk} dB, dễ vỡ tiếng")
    print(f"file cuối: {vd:.1f} giây, {lu} LUFS, đỉnh {pk} dB"); [print("  ⚠", x) for x in w]
    if not w: print("  không thấy lỗi đo được — vẫn phải tự xem cả video có tiếng trước khi đăng")


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else ""; f = globals().get(f"cmd_{c}")
    if not f or len(sys.argv) < 3: sys.exit(__doc__)
    sys.exit(1 if f(*sys.argv[2:]) else 0)
