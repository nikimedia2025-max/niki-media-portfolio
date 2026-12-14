#!/usr/bin/env python3
"""setup.py — cài template cho kênh của bạn. Không gửi gì ra ngoài, không cần key.
  python3 setup/setup.py status     đã có gì, còn thiếu gì
  python3 setup/setup.py ask        phỏng vấn trong terminal (trong Claude Code thì gõ "bắt đầu")
  python3 setup/setup.py validate   soát channel.json
  python3 setup/setup.py install    tạo .venv và cài thư viện Python
  python3 setup/setup.py apply      viết CLAUDE.md và channel/ từ câu trả lời
"""
import json, os, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; CFG = ROOT / "channel.json"; T = ROOT / "setup/templates"
GROUPS = json.loads((ROOT / "setup/interview.json").read_text(encoding="utf-8"))["groups"]; QS = [q for g in GROUPS for q in g["questions"]]
PY = ROOT / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python"); UNSTYLED = "CHUA-CO-PHONG-CACH"
if os.name != "nt": os.environ["PATH"] = os.pathsep.join(["/opt/homebrew/bin", "/usr/local/bin", os.environ.get("PATH", "")])
sys.path.insert(0, str(ROOT / "pipeline/lib"))


def get(d, key):
    for p in key.split("."): d = d.get(p) if isinstance(d, dict) else None
    return d


def put(d, key, v):
    *a, z = key.split(".")
    for p in a: d = d.setdefault(p, {})
    d[z] = v


def read(): return json.loads(CFG.read_text(encoding="utf-8")) if CFG.exists() else {}
def active(q, c): return all(get(c, k) == v for k, v in q.get("if", {}).items())


def problems(c):
    out = [f'thiếu: {q["ask"]}  ({q["key"]})' for q in QS if q.get("required") and active(q, c) and not get(c, q["key"])]
    out += [f'{q["key"]}: "{get(c, q["key"])}" không hợp lệ, chọn một trong {", ".join(q["choices"])}' for q in QS if q.get("choices") and get(c, q["key"]) and get(c, q["key"]) not in q["choices"]]
    cmd = get(c, "voice.command")
    if get(c, "voice.mode") == "command" and not (isinstance(cmd, list) and any("{out}" in x for x in cmd) and any("{text}" in x for x in cmd)): out.append('voice.command phải là danh sách có {text} và {out}')
    return out


def ask():
    c = read()
    for g in GROUPS:
        print(f'\n== {g["name"]} ==')
        for q in g["questions"]:
            if not active(q, c): continue
            old = get(c, q["key"])
            for k, v in q.get("choices", {}).items(): print(f"   {k}: {v}")
            while True:
                a = input(f'{q["ask"]}' + (f" [{old}]" if old else "" if q.get("required") else " (bỏ trống được)") + "\n> ").strip() or old
                if a or not q.get("required"): break
            if a:
                import shlex; put(c, q["key"], shlex.split(a) if q.get("type") == "list" and isinstance(a, str) else a)
            CFG.write_text(json.dumps(c, indent=1, ensure_ascii=False), encoding="utf-8")
    validate()


def validate():
    p = problems(read()); [print("LỖI ", x) for x in p]; print("channel.json: " + (f"{len(p)} chỗ phải trả lời" if p else "đủ")); return len(p)


def status():
    import config
    c = read(); css = ROOT / "channel/style.css"; ok = lambda b, n, h="": print(f'  {"✓" if b else "✗"} {n}' + ("" if b else f"  → {h}"))
    print("Phỏng vấn"); ok(c and not problems(c), "channel.json", "gõ \"bắt đầu\" trong Claude Code, hoặc setup.py ask")
    print("Kênh"); ok((ROOT / "channel/pipeline.md").exists(), "quy trình của kênh", "setup.py apply"); ok(css.exists() and UNSTYLED not in css.read_text(encoding="utf-8"), "phong cách (channel/style.css)", "Claude viết theo câu trả lời nhóm 4, gửi khung thử cho bạn duyệt")
    print("Máy"); ok(sys.version_info >= (3, 10) or shutil.which("uv"), "Python 3.10 trở lên", "python.org")
    for n in ("node", "ffmpeg", "ffprobe"): ok(shutil.which(n), n, "cài rồi chạy lại")
    ok(config.find_chrome(), "Chrome hoặc Chromium", "cài, hoặc đặt CHROME_PATH"); ok(PY.exists(), "thư viện Python", "setup.py install")


def install():
    if shutil.which("uv"): run = [["uv", "venv", "--python", "3.12", "--allow-existing", ".venv"], ["uv", "pip", "install", "--python", PY, "-r", "requirements.txt"]]
    else: run = [[sys.executable, "-m", "venv", ".venv"], [PY, "-m", "pip", "install", "-r", "requirements.txt"]]
    for r in run: subprocess.run([str(x) for x in r], cwd=ROOT, check=True)
    print("xong. Lần ghép giọng đầu tiên sẽ tải mô hình nghe chữ (khoảng 480 MB), chạy trên máy.")


def apply():
    c = read()
    if validate(): return 1
    lab = {q["key"]: q["ask"] for q in QS}; txt = lambda v: " ".join(v) if isinstance(v, list) else str(v)
    md = "\n".join(f'\n## {g["name"]}\n' + "\n".join(f'- **{q["ask"]}**\n  {txt(get(c, q["key"])) if get(c, q["key"]) else "_chưa trả lời_"}' for q in g["questions"] if active(q, c)) for g in GROUPS)
    (ROOT / "channel").mkdir(exist_ok=True); (ROOT / "channel/interview.md").write_text(f'# {c["name"]} — câu trả lời của chủ kênh\n\nSinh từ channel.json; sửa ở đó rồi chạy `setup.py apply`.\n{md}\n', encoding="utf-8")
    for n in ("pipeline.md", "rules.md", "style.css"):
        f = ROOT / "channel" / n
        if f.exists(): print(f"giữ nguyên channel/{n}")
        else: f.write_text((T / n).read_text(encoding="utf-8").replace("{{NAME}}", c["name"]).replace("{{STEPS}}", txt(get(c, "workflow.steps"))).replace("{{DOES}}", txt(get(c, "workflow.claude_does"))).replace("{{APPROVALS}}", txt(get(c, "workflow.approvals"))).replace("{{MISTAKES}}", txt(get(c, "rules.past_mistakes") or "(chưa có)")).replace("{{MUST}}", txt(get(c, "rules.must") or "(chưa có)")).replace("{{NEVER}}", txt(get(c, "look.never") or "(chưa có)")), encoding="utf-8"); print(f"viết channel/{n}")
    A, Z = "<!-- TEMPLATE:DAU -->", "<!-- TEMPLATE:CUOI -->"; f = ROOT / "CLAUDE.md"; old = f.read_text(encoding="utf-8") if f.exists() else ""
    block = A + "\n" + (T / "CLAUDE.channel.md").read_text(encoding="utf-8").replace("{{NAME}}", c["name"]).replace("{{LANG}}", c["language"]).strip() + "\n" + Z
    tail = old.split(Z, 1)[1] if Z in old else "\n\n## Ghi thêm của chủ kênh\n"
    f.write_text(block + tail, encoding="utf-8"); print(f'CLAUDE.md của "{c["name"]}" đã viết'); status()


if __name__ == "__main__":
    f = {"status": status, "ask": ask, "validate": validate, "install": install, "apply": apply}.get(sys.argv[1] if len(sys.argv) > 1 else "status")
    sys.exit((f() or 0) if f else __doc__)
