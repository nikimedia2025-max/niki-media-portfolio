"""Access control for LAN mode.

When the studio is opened from another device by IP address, every request
from a non-loopback client must carry a valid session cookie (set by the
login page) or an ``Authorization: Bearer <access key>`` header. Requests
from the Mac itself (127.0.0.1 / ::1) are always allowed, so ``./start.sh``
keeps working with no login.
"""

from __future__ import annotations

import hashlib
import hmac
import html
import time
from collections import defaultdict

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

COOKIE = "alex_session"
LOOPBACK = {"127.0.0.1", "::1", "localhost"}
PUBLIC_PATHS = {"/login", "/api/login", "/api/health"}
MAX_FAILS = 5
LOCKOUT_SECONDS = 60


def client_host(request: Request) -> str:
    return request.client.host if request.client else ""


def is_loopback(request: Request) -> bool:
    return client_host(request) in LOOPBACK


def session_token(key: str) -> str:
    return hmac.new(key.encode(), b"alex-voice-studio-session-v1", hashlib.sha256).hexdigest()


class AccessGuard:
    def __init__(self, access_key: str | None):
        self.key = access_key or None
        self.token = session_token(self.key) if self.key else None
        self._fails: dict[str, list[float]] = defaultdict(list)

    @property
    def enabled(self) -> bool:
        return self.key is not None

    def authorised(self, request: Request) -> bool:
        if not self.enabled or is_loopback(request):
            return True
        cookie = request.cookies.get(COOKIE, "")
        if cookie and hmac.compare_digest(cookie, self.token):
            return True
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            return hmac.compare_digest(auth[7:].strip(), self.key)
        return False

    def locked(self, host: str) -> bool:
        now = time.time()
        self._fails[host] = [t for t in self._fails[host] if now - t < LOCKOUT_SECONDS]
        return len(self._fails[host]) >= MAX_FAILS

    def check_key(self, host: str, key: str) -> bool:
        if self.locked(host):
            return False
        if self.key and hmac.compare_digest(key.strip(), self.key):
            self._fails.pop(host, None)
            return True
        self._fails[host].append(time.time())
        return False

    async def middleware(self, request: Request, call_next):
        path = request.url.path
        if path in PUBLIC_PATHS or path.startswith("/assets/") or self.authorised(request):
            return await call_next(request)
        if path.startswith("/api/"):
            return JSONResponse({"detail": "Access key required"}, status_code=401)
        return RedirectResponse("/login", status_code=303)


def login_page(error: str = "") -> HTMLResponse:
    err = f'<p class="err">{html.escape(error)}</p>' if error else ""
    return HTMLResponse(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Alex AI Voice Studio · Sign in</title>
<style>
body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#08090b;color:#e3e7ee;
font:15px/1.5 -apple-system,"SF Pro Text",Inter,system-ui,sans-serif}}
form{{width:min(360px,90vw);background:#0d0f13;border:1px solid #1f242c;border-radius:14px;padding:28px}}
h1{{font-size:14px;letter-spacing:.18em;margin:0 0 4px}} p{{color:#8a94a3;font-size:13px;margin:0 0 18px}}
input{{width:100%;box-sizing:border-box;background:#161a20;border:1px solid #2a313b;border-radius:9px;
color:#e3e7ee;padding:11px 12px;font:16px ui-monospace,Menlo,monospace;letter-spacing:.08em}}
input:focus{{outline:none;border-color:#f5a524}}
button{{margin-top:14px;width:100%;padding:11px;border:0;border-radius:9px;background:#f5a524;color:#08090b;
font-weight:600;font-size:15px;cursor:pointer}} .err{{color:#f87171;margin:12px 0 0}}
</style></head><body>
<form method="post" action="/api/login">
<h1>ALEX AI VOICE STUDIO</h1>
<p>Enter the access key shown in the Mac's Terminal when the studio started (<code>./start.sh --lan</code>).</p>
<input name="key" type="password" autocomplete="current-password" autofocus required placeholder="Access key">
<button type="submit">Open studio</button>{err}
</form></body></html>""")
