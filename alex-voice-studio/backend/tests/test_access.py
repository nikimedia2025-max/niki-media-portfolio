from fastapi.testclient import TestClient

from app.main import create_app


def lan_client(settings, engine):
    settings.access_key = "secret-key-123"
    # TestClient reports the client host as "testclient": a remote device.
    return TestClient(create_app(settings, engine, start_worker=False), follow_redirects=False)


def test_remote_requires_key(settings, engine):
    with lan_client(settings, engine) as c:
        assert c.get("/api/health").status_code == 200
        assert c.get("/api/voices").status_code == 401
        assert c.get("/").status_code == 303
        assert "Access key" in c.get("/login").text
        bad = c.post("/api/login", data={"key": "nope"})
        assert bad.status_code == 401
        ok = c.post("/api/login", data={"key": "secret-key-123"})
        assert ok.status_code == 303 and "alex_session" in ok.cookies
        assert c.get("/api/voices").status_code == 200
        sysinfo = c.get("/api/system").json()
        assert sysinfo["client_is_local"] is False and sysinfo["access_protected"] is True
        assert c.post("/api/reveal-outputs").status_code == 403


def test_bearer_header(settings, engine):
    with lan_client(settings, engine) as c:
        r = c.get("/api/voices", headers={"Authorization": "Bearer secret-key-123"})
        assert r.status_code == 200


def test_lockout_after_repeated_failures(settings, engine):
    with lan_client(settings, engine) as c:
        for _ in range(5):
            c.post("/api/login", data={"key": "wrong"})
        assert c.post("/api/login", data={"key": "secret-key-123"}).status_code == 429


def test_no_key_means_open(client):
    assert client.get("/api/voices").status_code == 200
