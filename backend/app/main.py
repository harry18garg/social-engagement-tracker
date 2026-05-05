"""FastAPI entrypoint for the Social Media Engagement Tracker."""

from __future__ import annotations

from pathlib import Path
from typing import Any

# Use the OS certificate store so corporate TLS-inspection proxies are trusted.
# Must run BEFORE httpx/ssl is configured by other modules.
try:
    import truststore

    truststore.inject_into_ssl()
except Exception:  # pragma: no cover — truststore is best-effort.
    pass

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .ai import answer_question, generate_insights
from .aggregator import build_dashboard, collect_posts
from .config import load_settings, redact, save_settings
from .db import init_db
from .models import (
    ChatRequest,
    ChatResponse,
    DashboardResponse,
    InsightResponse,
    SettingsPayload,
)

FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"

app = FastAPI(title="Social Engagement Tracker", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok"}


@app.on_event("startup")
async def _startup() -> None:
    await init_db()


@app.get("/api/dashboard", response_model=DashboardResponse)
async def dashboard() -> DashboardResponse:
    return await build_dashboard()


@app.get("/api/insights", response_model=InsightResponse)
async def insights() -> InsightResponse:
    posts = await collect_posts()
    return generate_insights(posts)


@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Empty question.")
    posts = await collect_posts()
    answer, citations = answer_question(req.question, posts)
    return ChatResponse(answer=answer, citations=citations)


@app.get("/api/settings")
async def get_settings() -> dict:
    return redact(load_settings())


@app.put("/api/settings")
async def update_settings(payload: SettingsPayload) -> dict:
    current = load_settings()
    incoming = payload.model_dump()
    # Preserve existing secrets when the client sends the masked placeholder.
    for name, p in incoming.get("platforms", {}).items():
        existing = current.get("platforms", {}).get(name, {})
        for key in ("access_token", "api_key", "bearer_token"):
            if key in p and p.get(key) in ("", "••••••••"):
                p[key] = existing.get(key, "")
    if incoming.get("ai", {}).get("api_key") in ("", "••••••••"):
        incoming["ai"]["api_key"] = current.get("ai", {}).get("api_key", "")
    save_settings(incoming)
    return redact(load_settings())


def _resolve_secret(submitted: str | None, saved: str | None) -> str:
    """Form may send '' or the masked placeholder when secret is unchanged."""
    if submitted and submitted not in ("", "••••••••"):
        return submitted
    return saved or ""


async def _validate_youtube(creds: dict[str, Any]) -> dict[str, Any]:
    saved = load_settings().get("platforms", {}).get("youtube", {})
    api_key = _resolve_secret(creds.get("api_key"), saved.get("api_key"))
    channel_id = (creds.get("channel_id") or saved.get("channel_id") or "").strip()
    if not api_key:
        return {"ok": False, "message": "API key is required."}
    if channel_id:
        url = "https://www.googleapis.com/youtube/v3/channels"
        params: dict[str, Any] = {"key": api_key, "part": "snippet,statistics"}
        # Accept channel IDs (UCxxx), @handles, or legacy usernames.
        if channel_id.startswith("UC") and len(channel_id) >= 20:
            params["id"] = channel_id
        elif channel_id.startswith("@"):
            params["forHandle"] = channel_id
        else:
            params["forUsername"] = channel_id
    else:
        # No channel id yet — call a key-only endpoint to validate the key itself.
        url = "https://www.googleapis.com/youtube/v3/videos"
        params = {"key": api_key, "part": "snippet", "chart": "mostPopular", "maxResults": 1}
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(url, params=params)
    except httpx.HTTPError as exc:
        return {"ok": False, "message": f"Network error contacting YouTube: {exc}"}
    if r.status_code == 200:
        data = r.json()
        items = data.get("items", [])
        if channel_id:
            if not items:
                return {"ok": False, "message": f"No channel found for ID '{channel_id}'."}
            sn = items[0].get("snippet", {})
            stats = items[0].get("statistics", {})
            return {
                "ok": True,
                "message": f"Connected to '{sn.get('title', 'channel')}'.",
                "details": {
                    "title": sn.get("title"),
                    "subscribers": stats.get("subscriberCount"),
                    "videos": stats.get("videoCount"),
                    "views": stats.get("viewCount"),
                },
            }
        return {"ok": True, "message": "API key is valid. Add a Channel ID to fetch your channel."}
    # Surface Google's error message when present.
    try:
        err = r.json().get("error", {})
        msg = err.get("message") or f"HTTP {r.status_code}"
    except Exception:
        msg = f"HTTP {r.status_code}"
    return {"ok": False, "message": f"YouTube API rejected the request: {msg}"}


@app.post("/api/settings/validate/{platform}")
async def validate_platform(platform: str, payload: dict[str, Any]) -> dict[str, Any]:
    creds = payload.get("credentials") or {}
    if platform == "youtube":
        return await _validate_youtube(creds)
    raise HTTPException(status_code=400, detail=f"Validation not implemented for '{platform}'.")


# Static frontend mounting — served from /
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(str(FRONTEND_DIR / "index.html"))

    @app.get("/settings")
    async def settings_page() -> FileResponse:
        return FileResponse(str(FRONTEND_DIR / "settings.html"))

    @app.get("/insights")
    async def insights_page() -> FileResponse:
        return FileResponse(str(FRONTEND_DIR / "insights.html"))
