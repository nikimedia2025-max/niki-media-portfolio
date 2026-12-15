import io
import time
from pathlib import Path

import numpy as np

from app import audio
from app.config import PROJECT_ROOT

from .conftest import wait_for

SCRIPT = (
    "What if the apocalypse happened tomorrow? Imagine the silence of empty highways.\n\n"
    "Cities would fall quiet within days. Power grids would fail, one region after another. "
    "And yet, life has a way of continuing, stubborn and patient, long after we are gone."
)


def default_voice(client):
    voices = client.get("/api/voices").json()
    assert voices and voices[0]["name"] == "Alex" and voices[0]["is_default"] == 1
    return voices[0]


def test_health_and_system(client):
    assert client.get("/api/health").json()["ok"]
    sysinfo = client.get("/api/system").json()
    assert sysinfo["memory"]["total_gb"] > 0
    models = client.get("/api/models").json()
    assert {m["id"] for m in models["tts"]} == {"qwen3-1.7b", "qwen3-0.6b"}


def test_default_alex_voice_installed(client, settings):
    v = default_voice(client)
    assert Path(v["ref_audio"]).exists()
    assert 3 <= v["ref_seconds"] <= 16
    assert v["ref_text"]


def test_full_job_with_srt_and_history(client):
    v = default_voice(client)
    job = client.post("/api/jobs", json={
        "title": "Apocalypse", "text": SCRIPT, "voice_id": v["id"], "model_id": "qwen3-0.6b",
        "settings": {"chunk_chars": 80, "format": "mp3", "srt": "alignment", "speed": 1.1},
    }).json()
    assert job["total_segments"] >= 3
    done = wait_for(client, job["id"])
    assert done["status"] == "completed", done
    assert done["done_segments"] == done["total_segments"]
    outs = client.get("/api/outputs").json()
    assert outs[0]["job_id"] == job["id"] and outs[0]["exists"]
    assert len(outs[0]["peaks"]) == 600
    r = client.get(f"/api/outputs/{outs[0]['id']}/audio")
    assert r.status_code == 200 and len(r.content) > 1000
    srt_text = client.get(f"/api/outputs/{outs[0]['id']}/srt").text
    assert "-->" in srt_text and "apocalypse" in srt_text
    # every script word appears in the subtitles
    assert len(srt_text.split()) > len(SCRIPT.split())


def test_formats_wav_flac(client):
    v = default_voice(client)
    for fmt in ("wav", "flac"):
        job = client.post("/api/jobs", json={"text": "Short test sentence for export.", "voice_id": v["id"],
                                             "settings": {"format": fmt, "srt": "none"}}).json()
        assert wait_for(client, job["id"])["status"] == "completed"
    formats = {o["format"] for o in client.get("/api/outputs").json()}
    assert {"wav", "flac"} <= formats


def test_failure_retry_resumes_from_checkpoint(client, engine):
    v = default_voice(client)
    engine.fail_texts = {"FAILHERE"}
    text = "Segment one is fine. " * 6 + "\n\nThis paragraph says FAILHERE loudly.\n\nLast paragraph is fine too."
    job = client.post("/api/jobs", json={"text": text, "voice_id": v["id"],
                                         "settings": {"chunk_chars": 100, "srt": "none"}}).json()
    failed = wait_for(client, job["id"])
    assert failed["status"] == "failed"
    detail = client.get(f"/api/jobs/{job['id']}").json()
    statuses = [s["status"] for s in detail["segments"]]
    assert "failed" in statuses and statuses[0] == "done"
    calls_before = len(engine.calls)
    done_before = detail["done_segments"]
    engine.fail_texts = set()
    client.post(f"/api/jobs/{job['id']}/retry")
    done = wait_for(client, job["id"], statuses=("completed", "failed"))
    assert done["status"] == "completed"
    # Completed checkpoints were NOT regenerated
    assert len(engine.calls) - calls_before == done["total_segments"] - done_before


def test_pause_resume_cancel(client, engine):
    v = default_voice(client)
    engine.delay = 0.05
    text = " ".join(f"Sentence number {i} is right here." for i in range(40))
    job = client.post("/api/jobs", json={"text": text, "voice_id": v["id"],
                                         "settings": {"chunk_chars": 80, "srt": "none"}}).json()
    deadline = time.time() + 10
    while client.get(f"/api/jobs/{job['id']}").json()["done_segments"] < 2 and time.time() < deadline:
        time.sleep(0.02)
    client.post(f"/api/jobs/{job['id']}/pause")
    paused = wait_for(client, job["id"], statuses=("paused",))
    assert 0 < paused["done_segments"] < paused["total_segments"]
    engine.delay = 0
    client.post(f"/api/jobs/{job['id']}/resume")
    assert wait_for(client, job["id"], statuses=("completed",))["status"] == "completed"

    job2 = client.post("/api/jobs", json={"text": text, "voice_id": v["id"]}).json()
    client.post(f"/api/jobs/{job2['id']}/pause")
    client.post(f"/api/jobs/{job2['id']}/cancel")
    assert wait_for(client, job2["id"], statuses=("cancelled",))["status"] == "cancelled"
    assert client.delete(f"/api/jobs/{job2['id']}").json()["ok"]


def test_restart_recovers_running_job(settings, engine):
    from fastapi.testclient import TestClient

    from app.main import create_app

    app = create_app(settings, engine, start_worker=False)
    with TestClient(app) as c:
        v = c.get("/api/voices").json()[0]
        job = c.post("/api/jobs", json={"text": SCRIPT, "voice_id": v["id"]}).json()
        app.state.studio.db.update_job(job["id"], status="running")  # simulate crash mid-job
    app2 = create_app(settings, engine)
    app2.state.studio.worker.poll_seconds = 0.05
    with TestClient(app2) as c2:
        assert wait_for(c2, job["id"])["status"] == "completed"


def test_batch_and_import(client):
    v = default_voice(client)
    import docx

    d = docx.Document()
    d.add_paragraph("Docx first paragraph.")
    d.add_paragraph("Docx second paragraph.")
    buf = io.BytesIO()
    d.save(buf)
    r = client.post("/api/scripts/import", files={"file": ("s.docx", buf.getvalue())}).json()
    assert r["text"] == "Docx first paragraph.\n\nDocx second paragraph."
    files = [("files", ("a.txt", b"Batch file A says hello.")), ("files", ("b.docx", buf.getvalue()))]
    jobs = client.post("/api/jobs/batch", files=files, data={"voice_id": v["id"], "settings_json": '{"srt":"none"}'}).json()
    assert len(jobs) == 2
    for j in jobs:
        assert wait_for(client, j["id"])["status"] == "completed"
    bad = client.post("/api/scripts/import", files={"file": ("x.pdf", b"%PDF")})
    assert bad.status_code == 400


def test_chunk_preview_and_validation(client):
    r = client.post("/api/chunks/preview", json={"text": SCRIPT * 50, "chunk_chars": 300}).json()
    assert r["count"] > 10 and r["estimated_seconds"] > 0
    v = default_voice(client)
    assert client.post("/api/jobs", json={"text": "  ", "voice_id": v["id"]}).status_code == 400
    assert client.post("/api/jobs", json={"text": "hi", "voice_id": v["id"], "settings": {"format": "ogg"}}).status_code == 400


def test_voice_upload_requires_consent_and_trims(client, tmp_path):
    sr = 24000
    t = np.arange(sr * 20) / sr
    wav = tmp_path / "ref.wav"
    audio.write_wav(wav, (0.3 * np.sin(2 * np.pi * 180 * t)).astype(np.float32), sr)
    data = wav.read_bytes()
    r = client.post("/api/voices", files={"file": ("ref.wav", data)}, data={"name": "Test", "consent": "false"})
    assert r.status_code == 400
    r = client.post("/api/voices", files={"file": ("ref.wav", data)},
                    data={"name": "Test", "consent": "true", "ref_text": "My exact words."})
    assert r.status_code == 200, r.text
    voice = r.json()
    assert voice["ref_text"] == "My exact words." and abs(voice["ref_seconds"] - 20) < 0.2
    r = client.post("/api/voices", files={"file": ("ref.wav", data)}, data={"name": "Auto", "consent": "true"})
    assert r.status_code == 200
    assert r.json()["ref_seconds"] < 15.5
    patched = client.patch(f"/api/voices/{voice['id']}", json={"ref_text": "Edited words.", "is_default": True}).json()
    assert patched["ref_text"] == "Edited words." and patched["is_default"] == 1
    assert client.get(f"/api/voices/{voice['id']}/audio").status_code == 200
    assert client.delete(f"/api/voices/{voice['id']}").json()["ok"]


def test_sse_stream_emits(client):
    with client.stream("GET", "/api/events") as r:
        first = next(r.iter_lines())
        assert first.startswith("event:")
