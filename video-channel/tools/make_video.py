#!/usr/bin/env python3
"""make_video.py — kịch bản → video hoàn chỉnh, một lệnh.

    .venv/bin/python tools/make_video.py <kịch-bản.txt> E01 "Tiêu đề" [--sheet] [--no-align] [--music ten.mp3]

Kịch bản: chữ tiếng Anh bình thường, mỗi đoạn cách nhau một dòng trống. (Nếu file đã đúng mẫu script.md
với "### p1 · 0.3" thì dùng nguyên, kể cả dòng "Hình:" tự viết.)
Các bước: chia câu thành beat và pack → script.md (dòng "Hình:" do auto.py chọn, sửa được) → giọng Kokoro
→ dựng cảnh tự động → bộ kiểm (lỗi thì tự giản lược beat đó, tối đa 3 lần) → render → nhạc, tiếng động,
chuẩn âm lượng → final/E01-video.mp4, E01.srt, E01-youtube.md.
Chạy lại cùng lệnh sau khi sửa script.md: chỉ beat đổi lời mới làm lại giọng.
--no-align  bỏ bước nghe chữ bằng whisper (khi không tải được mô hình): mốc chữ rải theo độ dài trong
            từng beat. Chữ có thể lệch giọng một chút — chỉ dùng để chạy thử.
"""
import argparse, json, re, subprocess, sys, time, importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "pipeline/lib"), str(REPO / "pipeline"), str(REPO / "channel")]
spec = importlib.util.spec_from_file_location("video", REPO / "pipeline/video.py"); V = importlib.util.module_from_spec(spec); spec.loader.exec_module(V)
import config, voice, qa_graphic, qa_overlap

T0 = time.time()
def log(m): print(f"[{(time.time() - T0) / 60:5.1f}′] {m}", flush=True)
PACK_BEATS = 24


# ---------- 1. chia kịch bản ----------
def sentences(par):
    par = re.sub(r"\s+", " ", par).strip()
    parts = re.split(r'(?<=[.!?…])["”’)]?\s+(?=["“(]?[A-Z0-9])', par)
    out = []
    for p in parts:
        if len(p.split()) > 32:          # câu quá dài: tách ở dấu phẩy/chấm phẩy/gạch
            chunks, cur = re.split(r"(?<=[,;:—])\s+", p), ""
            for c in chunks:
                if cur and len((cur + " " + c).split()) > 22: out.append(cur); cur = c
                else: cur = (cur + " " + c).strip()
            if cur: out.append(cur)
        else: out.append(p)
    merged = []
    for s in out:                        # câu quá ngắn: ghép với câu sau
        if merged and len(merged[-1].split()) < 6: merged[-1] += " " + s
        else: merged.append(s)
    return merged


def to_script(raw, code, title):
    if re.search(r"^### p\d+", raw, re.M): return raw
    pars = [p for p in re.split(r"\n\s*\n", raw.strip()) if p.strip()]
    lines, n = [f"# {code} · {title}", "", "<!-- Sinh bởi tools/make_video.py. Sửa lời ở dòng '>', đổi hình ở dòng 'Hình:' (xem channel/auto.py), rồi chạy lại lệnh. -->", ""], 0
    for pi, par in enumerate(pars):
        ss = sentences(par)
        for si, s in enumerate(ss):
            pack = n // PACK_BEATS + 1
            if n % PACK_BEATS > PACK_BEATS - 6 and si == 0: pack = n // PACK_BEATS + 2; n = (pack - 1) * PACK_BEATS   # sang pack mới ở đầu đoạn
            hold = .5 if si == len(ss) - 1 else .2
            lines += [f"### p{pack} · {hold}", f"> {s}", "Hình: ", ""]; n += 1
    return fill_visuals("\n".join(lines))


def fmt(spec):
    q = lambda v: v if not re.search(r'[\s"]', v) else v  # giá trị đã có ngoặc kép khi cần
    return " ".join(f"{k}={q(spec[k])}" for k in ("bg", "who", "pose", "face", "side", "enter", "tag", "top", "bottom", "fx") if spec.get(k) and k != "fx" or (k == "fx" and spec.get(k) and spec[k] != "qmarks")) + (" qmarks" if spec.get("fx") == "qmarks" else "")


def fill_visuals(md):
    """điền dòng Hình: bằng lựa chọn của đạo diễn tự động, theo từng pack"""
    import auto
    blocks = re.findall(r"^### (p\d+) · [\d.]+\n> (.*)\nHình: $", md, re.M); out = md
    for p in dict.fromkeys(b[0] for b in blocks):
        beats = [{"say": s, "visual": ""} for pk, s in blocks if pk == p]
        for (pk, s), sp in zip([b for b in blocks if b[0] == p], auto.plan(beats)):
            out = out.replace(f"> {s}\nHình: \n", f"> {s}\nHình: {fmt(sp)}\n", 1)
    return out


# ---------- 2. tiếng động tự tạo (của kênh, không vướng bản quyền) ----------
def make_sfx():
    gen = {"pop": "sine=f=880:d=0.09,afade=t=out:d=0.08,volume=0.6",
           "whoosh": "anoisesrc=d=0.45:c=pink:a=0.5,highpass=f=400,lowpass=f=3000,afade=t=in:d=0.2,afade=t=out:st=0.2:d=0.25",
           "stamp": "sine=f=90:d=0.25,afade=t=out:d=0.22,volume=1.4"}
    for k, f in gen.items():
        d = REPO / "sfx" / k; d.mkdir(parents=True, exist_ok=True)
        if not any(d.iterdir()): subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f, "-ar", "48000", str(d / f"nub-{k}.wav")], check=True)


# ---------- 3. kiểm và tự sửa ----------
def check_fix(ed, p):
    pd = ed / "_build" / p; lf = pd / "auto_level.json"
    for rnd in range(4):
        V.cmd_build(ed.name.split("-")[0], p)
        e, look = qa_graphic.check(pd); o = qa_overlap.check(pd); bad = {}
        for bid, t, msg in e + o + look: bad.setdefault(bid, msg)
        if not bad: break
        lv = json.loads(lf.read_text()) if lf.exists() else {}
        for bid, msg in bad.items(): lv[bid] = lv.get(bid, 0) + 1; log(f"  {p}: {bid} giản lược mức {lv[bid]} ({msg[:70]})")
        lf.write_text(json.dumps(lv))
    return V.cmd_check(ed.name.split("-")[0], p)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("script"); ap.add_argument("code"); ap.add_argument("title", nargs="?", default="")
    ap.add_argument("--sheet", action="store_true"); ap.add_argument("--no-align", action="store_true"); ap.add_argument("--music"); a = ap.parse_args()
    code = a.code; eds = sorted((REPO / "episodes").glob(f"{code}-*"))
    if not eds:
        slug = re.sub(r"[^a-z0-9]+", "-", (a.title or code).lower()).strip("-")[:40] or "tap"
        V.cmd_new(code, slug, a.title or code)
    ed = V.ep_dir(code); raw = Path(a.script).read_text(encoding="utf-8")
    (ed / "script.md").write_text(to_script(raw, code, a.title or code), encoding="utf-8")
    V.cmd_script(code)
    ep = V.load(ed / "episode.json"); ps = V.packs(ed); words = sum(len(b["say"].split()) for b in ep["beats"])
    log(f"{len(ep['beats'])} beat, {len(ps)} pack, {words} từ (≈ {words / 150:.1f} phút)")
    if a.title: ep["title"] = a.title
    music = a.music or ep.get("music") or next((m.name for m in sorted((REPO / "music").glob("*")) if m.suffix.lower() in (".mp3", ".wav", ".m4a", ".flac")), "")
    ep["music"] = music; V.save(ed / "episode.json", ep)
    if not music: log("⚠ chưa có nhạc trong music/ — video sẽ không có nhạc nền")
    for p in ps:
        f = ed / f"scenes_{p}.py"
        if not f.exists() or "auto.scenes_for" not in f.read_text(encoding="utf-8") and "scene = voice" in f.read_text(encoding="utf-8"): f.write_text('"""Cảnh tự động (channel/auto.py). Muốn vẽ riêng beat nào: định nghĩa hàm rồi SCENES["pXbYY"] = hàm."""\nimport sys, pathlib\n'
                                        'sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "channel")); import auto\n\nSCENES = auto.scenes_for(__file__)\n', encoding="utf-8")
    make_sfx()
    # giọng
    if a.no_align: voice.heard = lambda x: []; log("⚠ --no-align: không đo mốc chữ bằng whisper, chữ có thể lệch giọng một chút")
    else:
        try:
            from faster_whisper import WhisperModel; WhisperModel(config.VOICE["whisper_model"], device="cpu", compute_type="int8")
        except Exception as e:
            sys.exit(f"không tải được mô hình nghe chữ ({type(e).__name__}). Mở mạng tới huggingface.co, hoặc chạy thử với --no-align.")
    for p in ps: log(f"giọng {p}…"); voice.main(V.pack_dir(ed, p), ed / "voice")
    # cảnh + kiểm
    for p in ps:
        log(f"dựng + kiểm {p}…")
        if check_fix(ed, p): sys.exit(f"{p} vẫn còn lỗi sau khi giản lược — xem dòng LỖI/XEM ở trên, sửa dòng Hình: của beat đó rồi chạy lại")
        if a.sheet: V.cmd_sheet(code, p)
    for p in ps: log(f"render {p}…"); V.cmd_render(code, p)
    log("ghép nhạc, tiếng động, chuẩn âm lượng…"); V.cmd_master(code)
    # gói đăng YouTube
    off, rows = 0.0, []
    for p in ps:
        tm = json.loads((ed / "_build" / p / "timing.json").read_text()); first = tm["beats"][0]["words"]
        rows.append(f"{int(off // 60)}:{int(off % 60):02d} " + " ".join(w["text"] for w in first[:7]).rstrip(",.;:") + "…"); off += V.dur(ed / "_build/renders" / f"{p}.mp4")
    (ed / "final" / f"{code}-youtube.md").write_text(f"# {ep['title']}\n\n## Mô tả\n{ep['beats'][0]['say']}\n\nChapters:\n" + "\n".join(rows)
                                                   + "\n\n## Phụ đề\n" + f"{code}.srt\n\n## Nhạc\n{music or '(không có)'}\n", encoding="utf-8")
    log(f"XONG → {ed / 'final' / f'{code}-video.mp4'}")


if __name__ == "__main__": main()
