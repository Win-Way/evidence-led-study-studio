"""Local-first study studio: serves course content and stores learner progress in SQLite.

Run:  python -m app.server            (open, no password)
      STUDIO_PASSWORD=... python -m app.server
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
COOKIE = "studio_session"
MAX_VALUE = 100_000
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'")


def _key(value: object, limit: int = 150) -> str:
    if not isinstance(value, str) or not 1 <= len(value) <= limit or value in {"__proto__", "constructor", "prototype"}:
        raise HTTPException(422, "Invalid key")
    return value


def load_content(content_dir: Path) -> dict:
    """Sprint cards plus every simulator spec in content_dir/simulators/*.json."""
    sprint = json.loads((content_dir / "sprint.json").read_text(encoding="utf-8"))
    sims = {}
    for path in sorted((content_dir / "simulators").glob("*.json")):
        spec = json.loads(path.read_text(encoding="utf-8"))
        sims[spec["id"]] = spec
    sprint["simulators"] = sims
    return sprint


def create_app(content_dir: str | Path | None = None, data_dir: str | Path | None = None,
               password: str | None = None) -> FastAPI:
    content_dir = Path(content_dir or os.getenv("STUDIO_CONTENT", REPO / "content" / "sample")).resolve()
    data_dir = Path(data_dir or os.getenv("STUDIO_DATA", REPO / "data")).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    password = os.getenv("STUDIO_PASSWORD", "") if password is None else password
    secret = secrets.token_bytes(32)
    pw_digest = hashlib.sha256(password.encode()).digest() if password else b""
    token = hmac.new(secret, b"session", hashlib.sha256).hexdigest()

    db = sqlite3.connect(data_dir / "progress.sqlite3", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(
        "CREATE TABLE IF NOT EXISTS progress(key TEXT PRIMARY KEY, value TEXT NOT NULL, revision INTEGER NOT NULL, updated REAL NOT NULL);"
        "CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, type TEXT NOT NULL, item TEXT NOT NULL, data TEXT NOT NULL, time REAL NOT NULL);")
    lock = threading.Lock()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.db = db

    def authed(request: Request) -> bool:
        return not password or hmac.compare_digest(request.cookies.get(COOKIE, ""), token)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        path = request.url.path
        protected = path.startswith("/api/") and path not in {"/api/session", "/api/login"} or path.startswith("/content/")
        if protected and not authed(request):
            return JSONResponse({"detail": "Sign in required"}, status_code=401)
        if request.method not in {"GET", "HEAD"}:
            origin = request.headers.get("origin")
            if origin and origin.split("://", 1)[-1] != request.headers.get("host"):
                return JSONResponse({"detail": "Cross-origin request refused"}, status_code=403)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/session")
    def session(request: Request):
        return {"passwordRequired": bool(password), "authenticated": authed(request)}

    @app.post("/api/login")
    async def login(request: Request):
        body = await request.json()
        given = body.get("password") if isinstance(body, dict) else None
        if not password:
            return {"authenticated": True}
        if not isinstance(given, str) or not hmac.compare_digest(hashlib.sha256(given.encode()).digest(), pw_digest):
            time.sleep(0.5)
            raise HTTPException(401, "Wrong password")
        response = JSONResponse({"authenticated": True})
        response.set_cookie(COOKIE, token, httponly=True, samesite="strict",
                            secure=request.url.scheme == "https", max_age=60 * 60 * 24 * 30)
        return response

    @app.get("/api/content")
    def content():
        return load_content(content_dir)

    @app.get("/api/progress")
    def progress():
        rows = db.execute("SELECT key, value, revision FROM progress").fetchall()
        return {r["key"]: {"value": json.loads(r["value"]), "revision": r["revision"]} for r in rows}

    @app.put("/api/progress/{key}")
    async def put_progress(key: str, request: Request):
        _key(key)
        body = await request.json()
        if not isinstance(body, dict) or "value" not in body or not isinstance(body.get("revision", 0), int):
            raise HTTPException(422, "Expected {value, revision}")
        raw = json.dumps(body["value"], separators=(",", ":"))
        if len(raw) > MAX_VALUE:
            raise HTTPException(413, "Value too large")
        with lock, db:
            row = db.execute("SELECT revision FROM progress WHERE key=?", (key,)).fetchone()
            current = row["revision"] if row else 0
            if body.get("revision", 0) != current:
                raise HTTPException(409, "A newer saved version exists; reload first")
            db.execute("INSERT INTO progress VALUES(?,?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, "
                       "revision=excluded.revision, updated=excluded.updated", (key, raw, current + 1, time.time()))
        return {"revision": current + 1}

    @app.post("/api/events")
    async def events(request: Request):
        body = await request.json()
        if not isinstance(body, dict):
            raise HTTPException(422, "Object required")
        typ, item, data = _key(body.get("type"), 60), _key(body.get("item")), body.get("data", {})
        raw = json.dumps(data if isinstance(data, dict) else {}, separators=(",", ":"))
        if len(raw) > 10_000:
            raise HTTPException(413, "Event too large")
        with lock, db:
            db.execute("INSERT INTO events(type,item,data,time) VALUES(?,?,?,?)", (typ, item, raw, time.time()))
        return {"saved": True}

    @app.get("/")
    def index():
        return FileResponse(ROOT / "static" / "index.html")

    app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
    app.mount("/content", StaticFiles(directory=content_dir), name="content")
    return app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(create_app(), host=os.getenv("STUDIO_HOST", "127.0.0.1"), port=int(os.getenv("STUDIO_PORT", "8840")))
