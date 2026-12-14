"""auto.py — đạo diễn tự động của Nub: biến mỗi beat thành một cảnh người que, không cần viết code cảnh.

scenes_pX.py chỉ cần:
    import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "channel")); import auto
    SCENES = auto.scenes_for(__file__)
    # muốn tự vẽ riêng beat nào thì định nghĩa hàm rồi ghi đè: SCENES["p1b07"] = my_scene

Dòng "Hình:" trong script.md điều khiển cảnh (bỏ trống thì máy tự chọn theo lời đọc):
    Hình: bg=desert who=farmer pose=scared face=wow top=icon:ufo@fell tag=1947@1947 bottom=label:"Roswell, New Mexico"@Roswell fx=stamp:"CLASSIFIED"@buried say:"Nothing to see here!" side=right
  bg      desert night office board lab town paper
  who     nub theorist farmer soldier agent scientist detective reporter alien plain
  pose    stand point shrug think scared arms_up hips present hold      face  smile grin wow worry sly flat angry scared
  top     icon:<ufo|balloon|moon|pyramid|eye|camera|rocket|pin>   ·  polaroid:<icon>:"chú thích"
  tag     "1947"  (nhãn đỏ góc trên)
  bottom  label:"chữ"  ·  note:"chữ"  ·  file:"chữ"  ·  words  (cả câu hiện theo lời)  ·  none
  fx      stamp:"CHỮ"           say  "bong bóng"      qmarks  (dấu ? trên đầu)
  @từ = hiện đúng lúc từ đó được đọc (mặc định: rải đều đầu câu).
Chữ "*nhấn*" trong label/note/file thành tô vàng.
"""
import json, re, shlex, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import stick, deco

W_KEYS = {
    "bg": {"desert": "desert roswell sand ranch nevada arizona mexico crash wreckage field", "night": "night moon stars sky lights dark midnight orbit space",
           "office": "government official officials army military pentagon press statement report agency fbi cia department memo", "board": "theory theorists believers claim connect evidence clue clues conspiracy truth proof",
           "lab": "lab laboratory scientist scientists experiment research autopsy test tests nasa", "town": "town city people residents witnesses neighbors public crowd street"},
    "who": {"theorist": "theorists believers conspiracy claim insist convinced", "farmer": "farmer rancher ranch brazel", "soldier": "army military soldier soldiers officer major colonel base airfield",
            "agent": "cia fbi agent agents government secret classified cover", "scientist": "scientist scientists nasa researcher experiment autopsy professor", "detective": "investigate investigation investigators clue evidence",
            "reporter": "newspaper press reporter headline media news journalist", "alien": "alien aliens extraterrestrial creature bodies being beings"},
    "icon": {"ufo": "ufo ufos saucer saucers disc craft spacecraft flying", "balloon": "balloon balloons weather", "moon": "moon lunar apollo", "pyramid": "pyramid pyramids illuminati egypt",
             "eye": "watching surveillance spy spying eye eyes", "camera": "photo photos photograph film footage camera picture pictures", "rocket": "rocket launch nasa space mission"},
    "stamp": {"CLASSIFIED": "classified", "TOP SECRET": "secret secrets", "COVER-UP": "cover coverup cover-up", "DENIED": "denied deny denies", "CONFIRMED": "confirmed admitted", "MISSING": "missing vanished disappeared"},
}
INDEX = {cat: {w: k for k, ws in m.items() for w in ws.split()} for cat, m in W_KEYS.items()}
SCARY = set("scared terrifying terrified afraid fear strange mysterious dead died death bodies screaming horror eerie".split())
CLAIM = set("claim claims believe believers theorists insist say says argue suggest".split())
HIDE = set("secret secrets hidden hide hid cover classified government denied silence".split())
norm = lambda w: re.sub(r"[^\w-]", "", w).lower()


def _find(words, key):
    """từ đầu tiên trong câu có chứa key (đã chuẩn hoá) → chỉ số"""
    k = norm(key)
    return next((i for i, w in enumerate(words) if norm(w["text"]) == k or norm(w["text"]).startswith(k)), None)


COMMON = set("i but and the just so if for some many officials according maps pilots they he she it its we you".split())


def _phrase(text):
    """cụm tên riêng (chữ hoa, không phải chữ đầu câu) hoặc năm/số"""
    toks = text.split(); best, cur = [], []
    for i, t in enumerate(toks):
        c = re.sub(r"[^\w'’-]", "", t); start = i == 0 or re.search(r"[.!?…]$", toks[i - 1])
        if c and (c[0].isupper() and not start or c.isdigit() and cur) and c.lower() not in COMMON:
            cur.append(c);
            if re.search(r"[.;:!?]$", t): best = max(best, cur, key=len); cur = []
        else: best = max(best, cur, key=len); cur = []
    best = max(best, cur, key=len)
    return " ".join(best) if best else None


def infer(beat, prev):
    """chọn cảnh cho beat từ lời đọc, giữ liền mạch với beat trước"""
    text = beat["say"]; ws = [norm(w) for w in text.split()]; d = {}
    hit = lambda cat: next((INDEX[cat][w] for w in ws if w in INDEX[cat]), None)
    d["bg"] = hit("bg") or prev.get("bg") or "paper"
    d["who"] = hit("who") or (prev.get("who") if d["bg"] == prev.get("bg") else None) or "nub"
    end = text.rstrip()[-1:]
    if end == "?": d["pose"], d["face"] = "think", "worry"; d["fx"] = "qmarks"
    elif end == "!": d["pose"], d["face"] = "arms_up", "wow"
    elif set(ws) & SCARY: d["pose"], d["face"] = "scared", "scared"
    elif set(ws) & CLAIM: d["pose"], d["face"] = "point", "sly"
    elif set(ws) & HIDE: d["pose"], d["face"] = "hips", "sly"
    elif ws and ws[0] in ("but", "however", "yet"): d["pose"], d["face"] = "shrug", "flat"
    else: d["pose"], d["face"] = ["present", "stand", "think", "point"][beat["n"] % 4], ["smile", "grin", "flat", "smile"][beat["n"] % 4]
    ic = next(((INDEX["icon"][w], w) for w in ws if w in INDEX["icon"]), None)
    if ic: d["top"] = f"icon:{ic[0]}@{ic[1]}"
    yr = re.search(r"\b(1[5-9]\d\d|20\d\d)\b", text)
    if yr: d["tag"] = f"{yr[1]}@{yr[1]}"
    q = re.search(r'["“]([^"”]{3,40})["”]', text)
    ph = _phrase(text)
    st = next(((INDEX["stamp"][w], w) for w in ws if w in INDEX["stamp"]), None)
    if q: d["bottom"] = f'note:"{q[1]}"'
    elif st:
        i = ws.index(st[1]); obj = re.split(r"[,.;:!?]", " ".join(text.split()[i:i + 3]))[0]
        d["bottom"] = f'file:"{ph if ph and len(ph) >= 3 else obj}"'
    elif ph and len(ph) <= 34 and not (yr and ph == yr[1]): d["bottom"] = f'label:"{ph}"@{ph.split()[0]}'
    else: d["bottom"] = "words"
    if st and "fx" not in d: d["fx"] = f'stamp:"{st[0]}"@{st[1]}'
    return d


def parse(visual):
    d = {}
    try: toks = shlex.split(visual or "")
    except ValueError: toks = []
    for t in toks:
        k, sep, v = t.partition("=")
        if sep and k in ("bg", "who", "pose", "face", "top", "tag", "bottom", "fx", "side", "enter"): d[k] = v
        elif t.startswith("say:"): d["say"] = t[4:]
        elif t == "qmarks": d["fx"] = "qmarks"
    return d


def _split(v):
    """'note:"chữ"@từ' → (loại, đối số, từ)"""
    m = re.match(r'^([a-z]+)(?::(.*?))?(?:@([^@]+))?$', v or "")
    if not m: return None, None, None
    arg = m[2]; arg = arg[1:-1] if arg and arg[:1] == '"' and arg[-1:] == '"' else arg
    return m[1], arg, m[3]


def _hl(t): return re.sub(r"\*([^*]+)\*", r"<b>\1</b>", deco_esc(t))
def deco_esc(t): return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_scene(spec, level=0):
    """spec đã đủ khoá → hàm cảnh. level>0: bớt đồ vật (bộ kiểm báo lỗi thì tự giảm)."""
    def scene(s):
        words = s.t["words"]
        def when(key, default):
            if key:
                i = _find(words, key.split()[0])
                if i is not None: return max(.15, round(words[i]["start"] - s.start, 3))
            return default
        right = spec.get("side") == "right"
        cx0, cx1 = (100, 1360) if right else (600, 1820); cw = cx1 - cx0
        fx_, fy, fh = (1430, 380, 560) if right else (130, 380, 560)
        s.enter = spec.get("enter", "cut")
        deco.backdrop(s, spec["bg"])
        if s.enter != "cut": s.cue("whoosh", 0)
        f = stick.figure(s, "who", fx_, fy, who=spec["who"], pose=spec["pose"], face=spec["face"], h=fh, flip=right)
        stick.pop_in(s, f, .05) if s.enter == "cut" else s.show(f, 0, .01)
        stick.blink(s, f); stick.bob(s, f, .6, max(.7, s.dur - .5))
        top_used = False
        if level < 2 and spec.get("tag"):
            k, _, at = _split("x:" + spec["tag"]) if "@" in spec["tag"] else ("x", spec["tag"], None)
            label = spec["tag"].split("@")[0]
            tt = when(at, .3); deco.tag(s, "tag", cx0 + 40, 110, deco_esc(label), 100, tt); s.cue("pop", tt); top_used = True
        if level < 1 and spec.get("top"):
            k, arg, at = _split(spec["top"])
            if k == "icon" and arg in deco.ICONS: deco.icon(s, "icon", cx1 - 360, 90, 300, arg, when(at, .4), float_=True); top_used = True
            elif k == "polaroid":
                name, _, cap = (arg or "").partition(":")
                if name in deco.ICONS: deco.polaroid(s, "pol", cx1 - 340, 70, 260, deco.ICONS[name], deco_esc(cap.strip('"')), when(at, .4)); top_used = True
        k, arg, at = _split(spec.get("bottom", "words"))
        y = 480 if top_used else 300
        if level >= 3: k = "words"
        if k == "label" and arg:
            short = len(arg) <= 22
            deco.label(s, "lab", cx0 + 40, y + 60, _hl(arg), 104 if short else 84, when(at, .35), underline=False, w=None if short else cw - 80)
            if short: s.draw("labu", cx0 + 40, y + 60 + 120, min(cw - 80, int(len(arg) * 46)), 24, f"M4 12 Q{int(len(arg) * 14)} 2 {int(len(arg) * 25)} 12 T{min(cw - 84, int(len(arg) * 46) - 4)} 10", when(at, .35) + .35, dur=.45, color=deco.RED, width=7)
        elif k == "note" and arg:
            deco.note(s, "note", cx0 + 120, y + 20, min(860, cw - 160), f'<div style="font-size:{84 if len(arg) < 26 else 64}px;text-align:center;line-height:1.05">{_hl(arg)}</div>', when(at, .35))
        elif k == "file" and arg:
            deco.file(s, "file", cx0 + 60, y + 40, min(960, cw - 100), f'<div style="font-size:{72 if len(arg) < 28 else 58}px;line-height:1.08">{_hl(arg)}</div>', when(at, .35))
        elif k != "none":
            n = len(s.beat["say"]); size = 104 if n < 60 else 92 if n < 100 else 80 if n < 150 else 68
            s.words("w", cx0 + 30, (y - 40 if not top_used else y), size, cw - 60, align="left")
        fx = spec.get("fx") or ""
        if level < 2 and fx.startswith("stamp"):
            _, arg, at = _split(fx)
            deco.stamp(s, "stamp", cx1 - 470, y - 10 if top_used else y + 260, deco_esc(arg or "CLASSIFIED"), when(at, 1.0), size=60, tilt=-9); s.ok("stamp")
        elif level < 2 and fx == "qmarks":
            deco.qmarks(s, "q", fx_ + 130, fy - 110, .5)
        if level < 2 and spec.get("say"):
            bx = fx_ - 380 if right else fx_ + 170
            stick.say(s, "say", bx, fy - 140, deco_esc(spec["say"][:30]), when(None, .6), size=54); s.ok("say")
        if spec.get("top", "").startswith("icon"): s.ok("icon")
        s.drift(1.0, 1.025)
    return scene


def plan(beats):
    """spec cho cả pack: Hình: ghi gì thì theo đó, còn lại suy từ lời; đổi phía nhân vật mỗi khi đổi bối cảnh"""
    out, prev, side, cnt = [], {}, "left", 0
    for n, b in enumerate(beats):
        b = {**b, "n": n}; given = parse(b.get("visual")); auto = infer(b, prev)
        spec = {**auto, **given}
        cnt += 1
        if spec["bg"] == prev.get("bg") and cnt > 7 and "bg" not in given:        # cùng nền quá lâu: đổi cho đỡ chán
            alt = [k for k in ("board", "paper", "office", "town", "night") if k != spec["bg"]]
            spec["bg"] = alt[n % len(alt)]
        if spec["bg"] != prev.get("bg"):
            cnt = 0; side = "right" if side == "left" else "left"
            spec.setdefault("enter", ["wipe", "push", "fade"][n % 3])
        else: spec.setdefault("enter", "cut")
        spec.setdefault("side", side)
        out.append(spec); prev = spec
    return out


def scenes_for(scenes_file):
    """SCENES cho scenes_pX.py: đọc beat của pack từ episode.json, mức giản lược từ _build/pX/auto_level.json"""
    f = Path(scenes_file).resolve(); ed = f.parent; pack = f.stem.split("_")[1]
    beats = [b for b in json.loads((ed / "episode.json").read_text(encoding="utf-8"))["beats"] if b["pack"] == pack]
    lv_file = ed / "_build" / pack / "auto_level.json"; lv = json.loads(lv_file.read_text()) if lv_file.exists() else {}
    specs = plan(beats)
    (ed / "_build" / pack).mkdir(parents=True, exist_ok=True)
    (ed / "_build" / pack / "auto_plan.json").write_text(json.dumps({b["id"]: sp for b, sp in zip(beats, specs)}, indent=1, ensure_ascii=False))
    return {b["id"]: build_scene(sp, lv.get(b["id"], 0)) for b, sp in zip(beats, specs)}
