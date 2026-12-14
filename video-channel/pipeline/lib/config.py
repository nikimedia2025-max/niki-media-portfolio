"""config.py — đọc channel.json và tìm công cụ trên máy."""
import json, os, shutil
from pathlib import Path

PIPE = Path(__file__).resolve().parents[1]
REPO = PIPE.parent
_f = REPO / "channel.json"
CFG = json.loads(_f.read_text(encoding="utf-8")) if _f.exists() else {}
LANG = (CFG.get("language") or "en").split("-")[0].lower()
VIDEO = {"fps": 30, "lufs": -15, "lufs_short": -14, **(CFG.get("video") or {})}
VOICE = {"mode": "files", "gap": .25, "lead": .35, "tail": .8, "whisper_model": "small", **(CFG.get("voice") or {})}
SFX_DB = CFG.get("sfx_db") or {}


def frame(fmt):
    """khung hình theo format của tập"""
    return (1080, 1920) if fmt == "Short" else (1920, 1080)


def safe_box(w, h):
    """(x0, y0, x1, y1) vùng đặt chữ an toàn; đổi bằng video.safe_long / video.safe_short trong channel.json"""
    return tuple(VIDEO.get("safe_short", (48, 250, 1032, 1590))) if h > w else tuple(VIDEO.get("safe_long", (80, 70, 1840, 960)))


def find_chrome():
    cands = [os.environ.get("CHROME_PATH"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium",
             shutil.which("google-chrome"), shutil.which("google-chrome-stable"), shutil.which("chromium"), shutil.which("chromium-browser"),
             r"C:\Program Files\Google\Chrome\Application\chrome.exe"]
    return next((c for c in cands if c and Path(c).exists()), None)
