"""Small local web interface (Vietnamese). Runs only on this computer: http://127.0.0.1:7860"""
from __future__ import annotations

import json
import threading
import traceback
import uuid
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory

from .config import ROOT, load_settings
from .pipeline import PROJECTS, Project, run, slugify

CHAR_DIR = ROOT / "characters"
JOBS: dict[str, dict] = {}
LOCK = threading.Lock()


def _characters():
    out = []
    for d in sorted(CHAR_DIR.iterdir()):
        if d.is_dir() and any(p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} for p in d.iterdir()):
            meta = {}
            if (d / "character.json").exists():
                meta = json.loads((d / "character.json").read_text(encoding="utf-8"))
            out.append({"id": d.name, "name": meta.get("name", d.name)})
    return out


def create_app(config: str | None = None) -> Flask:
    app = Flask(__name__)

    @app.get("/")
    def index():
        return (Path(__file__).parent / "web.html").read_text(encoding="utf-8")

    @app.get("/api/characters")
    def characters():
        return jsonify(_characters())

    @app.post("/api/characters")
    def add_character():
        name = request.form.get("name", "").strip()
        files = request.files.getlist("images")
        if not name or not files:
            return jsonify(error="Cần tên nhân vật và ít nhất 1 ảnh mẫu."), 400
        d = CHAR_DIR / slugify(name)
        d.mkdir(parents=True, exist_ok=True)
        for i, f in enumerate(files[:4]):
            ext = Path(f.filename or "x.png").suffix.lower() or ".png"
            if ext not in {".png", ".jpg", ".jpeg", ".webp"}:
                return jsonify(error=f"Ảnh không hợp lệ: {f.filename}"), 400
            f.save(d / f"ref_{i + 1}{ext}")
        meta = {"id": d.name, "name": name,
                "description": request.form.get("description", "").strip(),
                "personality": request.form.get("personality", "").strip(), "is_host": True}
        (d / "character.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        return jsonify(id=d.name)

    @app.post("/api/run")
    def start():
        f = request.json or {}
        name = f.get("project") or "video"
        overrides = {"image": {"provider": f.get("image_provider", "gemini")},
                     "voice": {"provider": f.get("voice_provider", "edge")},
                     "style": {"burn_subtitles": bool(f.get("subtitles"))}}
        if f.get("voice"):
            overrides["voice"]["voice"] = f["voice"]
        settings = load_settings(config, overrides)
        project = Project(name)
        if f.get("storyboard"):  # edited storyboard from the review step
            project.save_storyboard(json.loads(f["storyboard"]))
        job = uuid.uuid4().hex[:8]
        JOBS[job] = {"log": [], "done": False, "error": None, "project": project.name,
                     "stage": "plan" if f.get("review") else "all"}

        def log(msg):
            with LOCK:
                JOBS[job]["log"].append(str(msg))

        def work():
            try:
                mode = f.get("mode")
                run(project, settings,
                    character_dir=str(CHAR_DIR / f["character"]) if f.get("character") else None,
                    topic=f.get("text") if mode == "topic" and not f.get("storyboard") else None,
                    script=f.get("text") if mode == "script" and not f.get("storyboard") else None,
                    minutes=float(f.get("minutes") or 8), notes=f.get("notes", ""),
                    keep_text=not f.get("polish"), stop_after_plan=bool(f.get("review")), log=log)
            except Exception as e:
                log(traceback.format_exc(limit=3))
                JOBS[job]["error"] = str(e)
            JOBS[job]["done"] = True

        threading.Thread(target=work, daemon=True).start()
        return jsonify(job=job)

    @app.get("/api/job/<job>")
    def job_status(job):
        j = JOBS.get(job) or abort(404)
        p = PROJECTS / j["project"]
        res = {k: j[k] for k in ("log", "done", "error", "project", "stage")}
        if j["done"] and (p / "storyboard.json").exists():
            res["storyboard"] = (p / "storyboard.json").read_text(encoding="utf-8")
        res["video"] = (p / "output" / "final.mp4").exists()
        return jsonify(res)

    @app.get("/files/<project>/<path:sub>")
    def files(project, sub):
        base = (PROJECTS / slugify(project)).resolve()
        target = (base / sub).resolve()
        if base not in target.parents:
            abort(404)
        return send_from_directory(target.parent, target.name)

    return app


def serve(port: int = 7860, config: str | None = None):
    print(f"Mở trình duyệt: http://127.0.0.1:{port}")
    create_app(config).run(host="127.0.0.1", port=port, debug=False, threaded=True)
