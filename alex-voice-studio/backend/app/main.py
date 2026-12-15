"""FastAPI application: REST API, server-sent progress events and the built UI."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import platform
import shutil
import subprocess
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, memory
from .access import COOKIE, AccessGuard, client_host, is_loopback, login_page
from .chunking import chunk_text, estimate_seconds, verify_chunks
from .config import MAX_CHUNK_CHARS, MIN_CHUNK_CHARS, NARRATION_WPM, STT_MODELS, TTS_MODELS, Settings, load_settings
from .db import Database
from .engine import BaseEngine, create_engine
from .text_import import ImportErrorBadFile, extract_script
from .voices import AUDIO_TYPES, DEFAULT_MAX_REF_SECONDS, create_voice, ensure_default_voice
from .worker import Worker, merge_settings

log = logging.getLogger("alex")


class AppState:
    def __init__(self, settings: Settings, engine: BaseEngine):
        self.settings = settings
        settings.ensure_dirs()
        self.db = Database(settings.db_path)
        self.engine = engine
        self.worker = Worker(self.db, engine, settings)
        self.downloads: dict[str, dict[str, Any]] = {}
        self.bootstrap_error: str | None = None


# ---- request models ---------------------------------------------------------
class ChunkPreviewIn(BaseModel):
    text: str
    chunk_chars: int = 400


class JobIn(BaseModel):
    title: str = ""
    text: str
    voice_id: str
    model_id: str = "qwen3-1.7b"
    settings: dict[str, Any] = Field(default_factory=dict)
    priority: bool = False


class VoicePatch(BaseModel):
    name: str | None = None
    style: str | None = None
    description: str | None = None
    ref_text: str | None = None
    language: str | None = None
    is_default: bool | None = None


def create_app(settings: Settings | None = None, engine: BaseEngine | None = None,
               start_worker: bool = True) -> FastAPI:
    settings = settings or load_settings()
    engine = engine or create_engine(settings.engine)
    state = AppState(settings, engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            ensure_default_voice(state.db, state.engine, settings)
        except Exception as exc:  # noqa: BLE001
            state.bootstrap_error = f"Could not install default Alex voice: {exc}"
            log.warning(state.bootstrap_error)
        if start_worker:
            state.worker.start()
        yield
        state.worker.stop()
        state.engine.unload()
        state.db.close()

    app = FastAPI(title="Alex AI Voice Studio", version=__version__, lifespan=lifespan)
    app.state.studio = state
    # The UI dev server runs on another localhost port.
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
        allow_methods=["*"], allow_headers=["*"],
    )
    guard = AccessGuard(settings.access_key)
    app.middleware("http")(guard.middleware)
    db = state.db
    worker = state.worker

    # ---- access (LAN mode) ------------------------------------------------------
    @app.get("/login", include_in_schema=False)
    def login_form(request: Request):
        if guard.authorised(request):
            return RedirectResponse("/", status_code=303)
        return login_page()

    @app.post("/api/login", include_in_schema=False)
    async def login(request: Request):
        host = client_host(request)
        if request.headers.get("content-type", "").startswith("application/json"):
            key = str((await request.json()).get("key", ""))
        else:
            key = str((await request.form()).get("key", ""))
        if not guard.enabled:
            return RedirectResponse("/", status_code=303)
        if guard.locked(host):
            return HTMLResponse(login_page("Too many attempts. Wait a minute and try again.").body, status_code=429)
        if not guard.check_key(host, key):
            return HTMLResponse(login_page("Wrong access key.").body, status_code=401)
        resp = RedirectResponse("/", status_code=303)
        resp.set_cookie(COOKIE, guard.token, max_age=30 * 86400, httponly=True, samesite="lax")
        return resp

    @app.post("/api/logout", include_in_schema=False)
    def logout():
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(COOKIE)
        return resp

    def require_local(request: Request, what: str) -> None:
        if not is_loopback(request):
            raise HTTPException(403, f"{what} only works on the Mac running the studio. Use Download instead.")

    def job_view(job: dict[str, Any]) -> dict[str, Any]:
        job = dict(job)
        job.pop("text", None)
        job["eta_seconds"] = worker.eta_seconds(job) if job["id"] == worker.current_job_id else None
        job["stage"] = worker.current_stage if job["id"] == worker.current_job_id else None
        return job

    def require(obj: Any, what: str) -> Any:
        if obj is None:
            raise HTTPException(404, f"{what} not found")
        return obj

    # ---- system -------------------------------------------------------------
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "version": __version__, "engine": engine.name}

    @app.get("/api/system")
    def system(request: Request) -> dict[str, Any]:
        return {
            "client_is_local": is_loopback(request),
            "access_protected": guard.enabled,
            "memory": memory.snapshot(),
            "engine": engine.status(),
            "worker": {"current_job": worker.current_job_id, "stage": worker.current_stage},
            "platform": {"system": platform.system(), "machine": platform.machine(),
                         "mac_ver": platform.mac_ver()[0]},
            "bootstrap_error": state.bootstrap_error,
            "data_dir": str(settings.data_dir),
        }

    # ---- models ---------------------------------------------------------------
    @app.get("/api/models")
    def models() -> dict[str, Any]:
        def view(spec):
            return {
                "id": spec.id, "repo": spec.repo, "label": spec.label, "size_gb": spec.size_gb,
                "description": spec.description, "kind": spec.kind,
                "downloaded": engine.is_downloaded(spec), "loaded": engine.loaded_id == spec.id,
                "download": state.downloads.get(spec.id),
            }
        return {"tts": [view(s) for s in TTS_MODELS.values()], "stt": [view(s) for s in STT_MODELS.values()],
                "default": settings.default_model}

    @app.post("/api/models/{model_id}/download")
    def download_model(model_id: str) -> dict[str, Any]:
        spec = TTS_MODELS.get(model_id) or STT_MODELS.get(model_id)
        require(spec, "Model")
        if state.downloads.get(model_id, {}).get("status") == "downloading":
            return state.downloads[model_id]

        def run() -> None:
            try:
                engine.download(spec)
                state.downloads[model_id] = {"status": "done"}
            except Exception as exc:  # noqa: BLE001
                state.downloads[model_id] = {"status": "error", "error": str(exc)}
            worker.notify()

        state.downloads[model_id] = {"status": "downloading", "started": time.time()}
        threading.Thread(target=run, daemon=True).start()
        return state.downloads[model_id]

    @app.post("/api/models/unload")
    def unload_model() -> dict[str, Any]:
        if worker.current_job_id:
            raise HTTPException(409, "A job is running; pause it before unloading the model")
        engine.unload()
        worker.notify()
        return engine.status()

    # ---- voices ---------------------------------------------------------------
    @app.get("/api/voices")
    def list_voices() -> list[dict[str, Any]]:
        return db.list_voices()

    @app.post("/api/voices")
    async def add_voice(
        file: UploadFile = File(...),
        name: str = Form(...),
        language: str = Form("english"),
        style: str = Form(""),
        description: str = Form(""),
        ref_text: str = Form(""),
        max_ref_seconds: float = Form(DEFAULT_MAX_REF_SECONDS),
        consent: bool = Form(False),
        is_default: bool = Form(False),
    ) -> dict[str, Any]:
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in AUDIO_TYPES:
            raise HTTPException(400, "Reference audio must be MP3 or WAV (also accepted: M4A, FLAC, AAC, OGG)")
        tmp = settings.uploads_dir / f"upload_{time.time_ns()}{suffix}"
        with tmp.open("wb") as fh:
            shutil.copyfileobj(file.file, fh)
        try:
            return await asyncio.to_thread(
                create_voice, db=db, engine=engine, settings=settings, source_file=tmp, name=name,
                language=language, style=style, description=description, ref_text=ref_text or None,
                max_ref_seconds=max_ref_seconds, consent=consent, is_default=is_default,
            )
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        finally:
            tmp.unlink(missing_ok=True)

    @app.patch("/api/voices/{voice_id}")
    def patch_voice(voice_id: str, patch: VoicePatch) -> dict[str, Any]:
        require(db.get_voice(voice_id), "Voice")
        fields = {k: v for k, v in patch.model_dump().items() if v is not None}
        if "is_default" in fields:
            fields["is_default"] = int(fields["is_default"])
        db.update_voice(voice_id, **fields)
        return db.get_voice(voice_id)

    @app.delete("/api/voices/{voice_id}")
    def delete_voice(voice_id: str) -> dict[str, Any]:
        require(db.get_voice(voice_id), "Voice")
        active = db.one("SELECT COUNT(*) AS n FROM jobs WHERE voice_id = ? AND status IN ('queued','running')",
                        (voice_id,))
        if active and active["n"]:
            raise HTTPException(409, "This voice has queued or running jobs")
        db.delete_voice(voice_id)
        shutil.rmtree(settings.voices_dir / voice_id, ignore_errors=True)
        return {"ok": True}

    @app.get("/api/voices/{voice_id}/audio")
    def voice_audio(voice_id: str, which: str = "reference") -> FileResponse:
        v = require(db.get_voice(voice_id), "Voice")
        path = Path(v["ref_audio"] if which == "reference" else v["source_audio"])
        if not path.exists():
            raise HTTPException(404, "Audio file missing")
        return FileResponse(path)

    # ---- scripts / chunking -----------------------------------------------------
    @app.post("/api/scripts/import")
    async def import_script(file: UploadFile = File(...)) -> dict[str, Any]:
        data = await file.read()
        try:
            text = extract_script(file.filename or "script.txt", data)
        except ImportErrorBadFile as exc:
            raise HTTPException(400, str(exc)) from exc
        return {"filename": file.filename, "text": text, "chars": len(text), "words": len(text.split())}

    @app.post("/api/chunks/preview")
    def chunk_preview(body: ChunkPreviewIn) -> dict[str, Any]:
        size = _clamp_chunk(body.chunk_chars)
        chunks = chunk_text(body.text, size, min_chars=MIN_CHUNK_CHARS // 2)
        verify_chunks(body.text, chunks)
        return {
            "chunk_chars": size,
            "count": len(chunks),
            "estimated_seconds": estimate_seconds(body.text, NARRATION_WPM),
            "chunks": [{"index": c.index, "text": c.text, "chars": c.char_count, "pause_after_ms": c.pause_after_ms}
                       for c in chunks[:500]],
            "truncated_preview": len(chunks) > 500,
        }

    def _clamp_chunk(n: int) -> int:
        return max(MIN_CHUNK_CHARS, min(MAX_CHUNK_CHARS, int(n)))

    def _submit(title: str, text: str, voice_id: str, model_id: str, user_settings: dict[str, Any],
                priority: bool = False) -> dict[str, Any]:
        if not text.strip():
            raise HTTPException(400, "Script is empty")
        require(db.get_voice(voice_id), "Voice")
        if model_id not in TTS_MODELS:
            raise HTTPException(400, f"Unknown model {model_id}")
        try:
            s = merge_settings(user_settings)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        s["chunk_chars"] = _clamp_chunk(s["chunk_chars"])
        chunks = chunk_text(text, s["chunk_chars"], min_chars=MIN_CHUNK_CHARS // 2)
        try:
            verify_chunks(text, chunks)  # never truncate silently
        except ValueError as exc:
            raise HTTPException(500, f"Refusing to queue: {exc}") from exc
        title = title.strip() or (text.strip().split("\n")[0][:60])
        job = db.create_job(title=title, voice_id=voice_id, model_id=model_id, text=text, settings=s,
                            segments=[(c.text, c.pause_after_ms) for c in chunks])
        if priority:
            db.update_job(job["id"], position=-time.time())
        worker.notify()
        return job_view(db.get_job(job["id"]))

    # ---- jobs ----------------------------------------------------------------
    @app.post("/api/jobs")
    def create_job(body: JobIn) -> dict[str, Any]:
        return _submit(body.title, body.text, body.voice_id, body.model_id, body.settings, body.priority)

    @app.post("/api/jobs/batch")
    async def create_batch(
        files: list[UploadFile] = File(...),
        voice_id: str = Form(...),
        model_id: str = Form("qwen3-1.7b"),
        settings_json: str = Form("{}"),
    ) -> list[dict[str, Any]]:
        try:
            user_settings = json.loads(settings_json)
        except json.JSONDecodeError as exc:
            raise HTTPException(400, "settings_json is not valid JSON") from exc
        jobs = []
        for f in files:
            try:
                text = extract_script(f.filename or "script.txt", await f.read())
            except ImportErrorBadFile as exc:
                raise HTTPException(400, f"{f.filename}: {exc}") from exc
            jobs.append(_submit(Path(f.filename or "script").stem, text, voice_id, model_id, user_settings))
        return jobs

    @app.get("/api/jobs")
    def list_jobs() -> list[dict[str, Any]]:
        return [job_view(j) for j in db.list_jobs()]

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict[str, Any]:
        job = require(db.get_job(job_id), "Job")
        view = job_view(job)
        view["text"] = job["text"]
        view["segments"] = [
            {k: s[k] for k in ("idx", "text", "status", "duration", "attempts", "error", "gen_seconds", "pause_after_ms")}
            for s in db.segments(job_id)
        ]
        return view

    @app.post("/api/jobs/{job_id}/pause")
    def pause_job(job_id: str) -> dict[str, Any]:
        require(db.get_job(job_id), "Job")
        if not db.transition(job_id, ("queued",), status="paused", message="Paused"):
            if db.get_job(job_id)["status"] == "running":
                worker.request(job_id, "pause")
        worker.notify()
        return job_view(db.get_job(job_id))

    @app.post("/api/jobs/{job_id}/resume")
    @app.post("/api/jobs/{job_id}/retry")
    def resume_job(job_id: str) -> dict[str, Any]:
        require(db.get_job(job_id), "Job")
        db.reset_failed_segments(job_id)
        db.transition(job_id, ("paused", "failed", "cancelled"), status="queued", error=None,
                      message="Queued (resuming from checkpoint)", finished_at=None)
        worker.notify()
        return job_view(db.get_job(job_id))

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel_job(job_id: str) -> dict[str, Any]:
        require(db.get_job(job_id), "Job")
        if not db.transition(job_id, ("queued", "paused", "failed"), status="cancelled", message="Cancelled",
                             finished_at=time.time()):
            if db.get_job(job_id)["status"] == "running":
                worker.request(job_id, "cancel")
        worker.notify()
        return job_view(db.get_job(job_id))

    @app.delete("/api/jobs/{job_id}")
    def delete_job(job_id: str) -> dict[str, Any]:
        job = require(db.get_job(job_id), "Job")
        if job["status"] == "running":
            raise HTTPException(409, "Cancel the job before deleting it")
        db.delete_job(job_id)
        shutil.rmtree(settings.jobs_dir / job_id, ignore_errors=True)
        worker.notify()
        return {"ok": True}

    @app.get("/api/jobs/{job_id}/segments/{idx}/audio")
    def segment_audio(job_id: str, idx: int) -> FileResponse:
        seg = db.one("SELECT * FROM segments WHERE job_id = ? AND idx = ?", (job_id, idx))
        seg = require(seg, "Segment")
        if not seg["path"] or not Path(seg["path"]).exists():
            raise HTTPException(404, "Segment audio not generated yet")
        return FileResponse(seg["path"], media_type="audio/wav")

    # ---- outputs / history ---------------------------------------------------------
    @app.get("/api/outputs")
    def list_outputs() -> list[dict[str, Any]]:
        outs = db.list_outputs()
        for o in outs:
            o["exists"] = Path(o["path"]).exists()
        return outs

    def _output_file(output_id: str, srt_file: bool = False) -> Path:
        o = require(db.get_output(output_id), "Output")
        p = o["srt_path"] if srt_file else o["path"]
        if not p or not Path(p).exists():
            raise HTTPException(404, "File no longer exists on disk")
        return Path(p)

    @app.get("/api/outputs/{output_id}/audio")
    def output_audio(output_id: str) -> FileResponse:
        return FileResponse(_output_file(output_id))

    @app.get("/api/outputs/{output_id}/download")
    def output_download(output_id: str) -> FileResponse:
        p = _output_file(output_id)
        return FileResponse(p, filename=p.name)

    @app.get("/api/outputs/{output_id}/srt")
    def output_srt(output_id: str) -> FileResponse:
        p = _output_file(output_id, srt_file=True)
        return FileResponse(p, filename=p.name, media_type="application/x-subrip")

    @app.post("/api/outputs/{output_id}/reveal")
    def reveal(output_id: str, request: Request) -> dict[str, Any]:
        require_local(request, "Reveal in Finder")
        p = _output_file(output_id)
        if platform.system() != "Darwin":
            raise HTTPException(501, f"Reveal in Finder is only available on macOS. File: {p}")
        subprocess.run(["open", "-R", str(p)], check=False)
        return {"ok": True, "path": str(p)}

    @app.post("/api/reveal-outputs")
    def reveal_folder(request: Request) -> dict[str, Any]:
        require_local(request, "Opening the outputs folder")
        if platform.system() != "Darwin":
            raise HTTPException(501, f"Only available on macOS. Folder: {settings.outputs_dir}")
        subprocess.run(["open", str(settings.outputs_dir)], check=False)
        return {"ok": True}

    @app.delete("/api/outputs/{output_id}")
    def delete_output(output_id: str, delete_file: bool = True) -> dict[str, Any]:
        o = require(db.get_output(output_id), "Output")
        if delete_file:
            for p in (o["path"], o["srt_path"]):
                if p:
                    Path(p).unlink(missing_ok=True)
        db.delete_output(output_id)
        return {"ok": True}

    # ---- live events (Server-Sent Events) --------------------------------------
    @app.get("/api/events")
    async def events(request: Request) -> StreamingResponse:
        async def stream():
            last_version = -1
            last_mem = 0.0
            while not await request.is_disconnected():
                now = time.time()
                if worker.version != last_version:
                    last_version = worker.version
                    payload = {"type": "jobs", "jobs": [job_view(j) for j in db.list_jobs()[:50]],
                               "engine": engine.status()}
                    yield f"event: jobs\ndata: {json.dumps(payload)}\n\n"
                if now - last_mem > 2.0:
                    last_mem = now
                    yield f"event: memory\ndata: {json.dumps(memory.snapshot())}\n\n"
                await asyncio.sleep(0.4)

        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    # ---- built frontend --------------------------------------------------------
    dist = settings.frontend_dist
    if (dist / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            candidate = (dist / path).resolve()
            if path and candidate.is_file() and dist.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(dist / "index.html")
    else:
        @app.get("/", include_in_schema=False)
        def no_ui() -> JSONResponse:
            return JSONResponse({"message": "UI not built. Run ./start.sh (it builds the frontend) or use the dev server."})

    return app


def run() -> None:
    import uvicorn  # noqa: PLC0415

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = load_settings()
    if settings.host not in ("127.0.0.1", "localhost", "::1"):
        if not settings.access_key and os.environ.get("ALEX_ALLOW_OPEN") != "1":
            raise SystemExit(
                f"Refusing to listen on {settings.host} without an access key. "
                "Use ./start.sh --lan (it creates one) or set ALEX_ACCESS_KEY."
            )
        log.warning("Listening on %s: other devices on your network can reach the studio%s.",
                    settings.host, " with the access key" if settings.access_key else " WITHOUT a password")
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, log_level="info")


if __name__ == "__main__":
    run()
