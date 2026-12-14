"""voice.py — biến giọng đọc của chủ kênh thành voice.wav + mốc từng chữ. Không gắn với dịch vụ giọng nào, không dùng key.

channel.json → voice.mode:
  files    chủ kênh thu hoặc tạo giọng bằng công cụ bất kỳ rồi bỏ vào episodes/<tập>/voice/:  p1b01.wav (từng beat) hoặc p1.wav (cả pack). wav/mp3/m4a/aiff/flac đều được.
  command  chạy lệnh của chủ kênh cho từng beat còn thiếu file. voice.command là danh sách, ví dụ ["say", "-f", "{text}", "-o", "{out}"]  ({text} = file chứa lời, {out} = file phải tạo, đuôi theo voice.command_ext).
           File đã tạo được giữ lại; chỉ beat đổi lời mới chạy lại.
  none     video không lời: mỗi beat dài theo số ghi trong script.md, chữ rải đều.
Mốc từng chữ đo bằng faster-whisper chạy trên máy.
"""
import difflib, hashlib, json, re, subprocess, sys
from pathlib import Path
import numpy as np, soundfile as sf
sys.path.insert(0, str(Path(__file__).parent))
import config

SR, V = 48000, config.VOICE
EXT = (".wav", ".mp3", ".m4a", ".aiff", ".aif", ".flac", ".ogg")
norm = lambda w: re.sub(r"[^\w]", "", w).lower()


def read(f):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def trim(x, thr=.006):
    k = np.where(np.abs(x) > thr)[0]
    return x if not len(k) else x[max(0, k[0] - int(.03 * SR)):min(len(x), k[-1] + int(.08 * SR))]


def find(d, stem): return next((d / (stem + e) for e in EXT if (d / (stem + e)).exists()), None)


def heard(x):
    from faster_whisper import WhisperModel
    from scipy.signal import resample_poly
    segs, _ = WhisperModel(V["whisper_model"], device="cpu", compute_type="int8").transcribe(resample_poly(x, 1, 3).astype(np.float32), language=config.LANG, word_timestamps=True)
    return [(w.word.strip(), float(w.start), float(w.end)) for s in segs for w in s.words]


def spread(words, a, b):
    """chia đoạn a..b cho các từ theo độ dài chữ"""
    n = [len(w) + 2 for w in words]; tot = sum(n); out, t = [], a
    for w, k in zip(words, n): out.append([t, t + (b - a) * k / tot]); t = out[-1][1]
    return out


def align(beats, x, spans):
    """beats: [từ…]; spans: [(đầu, cuối)] từng beat hoặc None (file cả pack) → mốc từng từ + tỉ lệ khớp"""
    flat = [(b, k) for b, ws in enumerate(beats) for k in range(len(ws))]; h = heard(x); got = {}
    m = difflib.SequenceMatcher(None, [norm(beats[b][k]) for b, k in flat], [norm(w[0]) for w in h], autojunk=False)
    for i, j, n in m.get_matching_blocks():
        for d in range(n): got[i + d] = [h[j + d][1], h[j + d][2]]
    pos, i = [None] * len(flat), 0
    while i < len(flat):      # từ không khớp: rải giữa hai từ đã khớp
        if i in got: pos[i] = got[i]; i += 1; continue
        j = i
        while j < len(flat) and j not in got: j += 1
        a = pos[i - 1][1] if i else 0.0; b = got[j][0] if j < len(flat) else len(x) / SR
        pos[i:j] = spread([beats[p][q] for p, q in flat[i:j]], a, max(a + .05, b)); i = j
    out = [[] for _ in beats]
    for (b, _), (s, e) in zip(flat, pos):
        if spans: s = min(max(s, spans[b][0]), spans[b][1]); e = min(max(e, s), spans[b][1])
        out[b].append((s, e))
    return out, len(got) / max(1, len(flat))


def main(pd, vd):
    pd, vd = Path(pd), Path(vd); beats = json.loads((pd / "beats.json").read_text()); pack = beats[0]["pack"]; vd.mkdir(exist_ok=True)
    show = [b["say"].split() for b in beats]; lead, tail, gap = V["lead"], V["tail"], V["gap"]; ratio = None
    if any(not w for w in show): sys.exit("có beat chưa có lời (dòng '> …' trong script.md)")
    if V["mode"] == "none":
        t, spans = lead, []
        for b in beats: d = max(b["hold"], 1.0); spans.append((t, t + d)); t += d
        x = np.zeros(int((t + tail) * SR), np.float32); words = [spread(w, *s) for w, s in zip(show, spans)]
    elif V["mode"] == "files" and find(vd, pack) and not find(vd, beats[0]["id"]):
        x = np.concatenate([np.zeros(int(lead * SR), np.float32), trim(read(find(vd, pack))), np.zeros(int(tail * SR), np.float32)])
        words, ratio = align(show, x, None); spans = [(w[0][0], w[-1][1]) for w in words]
    else:
        miss = []
        for b in beats:
            f = find(vd, b["id"])
            if V["mode"] == "command":
                h = hashlib.sha1((json.dumps(V["command"]) + (b.get("vo") or b["say"])).encode()).hexdigest()[:12]; mark = vd / f'{b["id"]}.hash'
                if not f or not mark.exists() or mark.read_text() != h:
                    txt = vd / f'{b["id"]}.txt'; txt.write_text(b.get("vo") or b["say"], encoding="utf-8"); f = vd / (b["id"] + V.get("command_ext", ".wav"))
                    subprocess.run([a.replace("{text}", str(txt)).replace("{out}", str(f)) for a in V["command"]], check=True); mark.write_text(h)
            if not f or not f.exists(): miss.append(b["id"])
        if miss: sys.exit(f"thiếu file giọng: {', '.join(miss)}  → bỏ vào {vd}/ (tên = mã beat, hoặc một file {pack}.wav cho cả pack)")
        parts, spans, t = [np.zeros(int(lead * SR), np.float32)], [], lead
        for b in beats:
            a = trim(read(find(vd, b["id"]))); d = len(a) / SR; q = gap + b["hold"]; spans.append((t, t + d)); parts += [a, np.zeros(int(q * SR), np.float32)]; t += d + q
        x = np.concatenate(parts + [np.zeros(int(tail * SR), np.float32)]); words, ratio = align(show, x, spans)
    (pd / "assets").mkdir(exist_ok=True); sf.write(pd / "assets/voice.wav", x, SR)
    tb = [{"id": b["id"], "start": round(s[0], 3), "end": round(s[1], 3), "words": [{"text": w, "start": round(p[0], 3), "end": round(p[1], 3)} for w, p in zip(ws, ps)]} for b, s, ws, ps in zip(beats, spans, show, words)]
    (pd / "timing.json").write_text(json.dumps({"duration": round(len(x) / SR, 3), "match": ratio, "beats": tb}, indent=1, ensure_ascii=False))
    print(f"{pack}: {len(x) / SR:.1f} giây" + (f", khớp lời {ratio:.0%}" if ratio is not None else ""))
    if ratio is not None and ratio < .85: print("  ⚠ giọng đọc khác kịch bản nhiều: nghe lại file, hoặc sửa script.md cho đúng lời đã đọc")
    ws = [w for b in tb for w in b["words"]]
    for a, b in zip(ws, ws[1:]):
        if b["start"] - a["end"] > 1.5: print(f'  ⚠ lặng {b["start"] - a["end"]:.1f} giây sau "{a["text"]}" ({a["end"]:.1f}s) — có chủ đích không?')


if __name__ == "__main__": main(*sys.argv[1:3])
