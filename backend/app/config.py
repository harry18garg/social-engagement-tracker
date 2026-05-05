"""Runtime configuration and persisted settings.

Settings are stored in a JSON file so the prototype works without a database.
In production this should move to a secrets manager (Azure Key Vault, AWS
Secrets Manager) and a relational store for non-secret config.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

CONFIG_DIR = Path(os.environ.get("APP_CONFIG_DIR", Path(__file__).resolve().parent.parent / "data"))
CONFIG_FILE = CONFIG_DIR / "settings.json"

DEFAULT_SETTINGS: dict[str, Any] = {
    "platforms": {
        "meta": {
            "enabled": False,
            "page_id": "",
            "access_token": "",
            "ig_business_id": "",
        },
        "youtube": {
            "enabled": False,
            "channel_id": "",
            "api_key": "",
        },
        "linkedin": {
            "enabled": False,
            "organization_urn": "",
            "access_token": "",
        },
        "x": {
            "enabled": False,
            "handle": "",
            "bearer_token": "",
        },
    },
    "ai": {
        "provider": "mock",
        "api_key": "",
        "model": "gpt-4o-mini",
    },
    "refresh_minutes": 60,
}


def _ensure_dir() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)


def load_settings() -> dict[str, Any]:
    _ensure_dir()
    if not CONFIG_FILE.exists():
        save_settings(DEFAULT_SETTINGS)
        return DEFAULT_SETTINGS.copy()
    with CONFIG_FILE.open("r", encoding="utf-8") as f:
        data = json.load(f)
    merged = DEFAULT_SETTINGS.copy()
    merged.update(data)
    return merged


def save_settings(settings: dict[str, Any]) -> dict[str, Any]:
    _ensure_dir()
    with CONFIG_FILE.open("w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
    return settings


def redact(settings: dict[str, Any]) -> dict[str, Any]:
    """Return a copy with secrets masked, safe to send to the browser."""
    masked = json.loads(json.dumps(settings))
    for platform in masked.get("platforms", {}).values():
        for key in ("access_token", "api_key", "bearer_token"):
            if platform.get(key):
                platform[key] = "••••••••"
    if masked.get("ai", {}).get("api_key"):
        masked["ai"]["api_key"] = "••••••••"
    return masked
