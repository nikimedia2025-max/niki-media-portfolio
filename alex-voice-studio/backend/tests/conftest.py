import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import PROJECT_ROOT, Settings  # noqa: E402
from app.engine import FakeEngine  # noqa: E402


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    s = Settings(
        data_dir=tmp_path / "data", host="127.0.0.1", port=0, engine="fake",
        default_model="qwen3-1.7b", stt_model="whisper-small",
        frontend_dist=tmp_path / "no-dist", assets_dir=PROJECT_ROOT / "assets",
    )
    s.ensure_dirs()
    return s


@pytest.fixture
def engine() -> FakeEngine:
    return FakeEngine()


@pytest.fixture
def client(settings, engine):
    from fastapi.testclient import TestClient

    from app.main import create_app

    app = create_app(settings, engine)
    app.state.studio.worker.poll_seconds = 0.05
    with TestClient(app) as c:
        yield c


def wait_for(client, job_id: str, statuses=("completed", "failed", "cancelled", "paused"), timeout=60.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in statuses:
            return job
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} did not reach {statuses}; last={job['status']} {job.get('message')}")
