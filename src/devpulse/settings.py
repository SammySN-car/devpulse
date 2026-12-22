from __future__ import annotations

import os
import re
from dataclasses import dataclass

from dotenv import load_dotenv

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

_ENV_KEYS = (
    "DISCORD_BOT_TOKEN",
    "DIGEST_CHANNEL_ID",
    "DIGEST_TIME",
    "MODEL",
    "WATCHLIST",
    "GITHUB_TOKEN",
    "DISCORD_OWNER_ID",
    "OLLAMA_URL",
    "DEVPULSE_DB",
    "RETENTION_DAYS",
)


@dataclass(frozen=True)
class Settings:
    discord_token: str
    digest_channel_id: int
    digest_time: str = "07:00"
    model: str = "qwen2.5:7b"
    watchlist: tuple[str, ...] = ()
    github_token: str | None = None
    owner_id: int | None = None
    ollama_url: str = "http://localhost:11434"
    db_path: str = "devpulse.db"
    retention_days: int = 0


def _env_int(key: str, default: int | None) -> int | None:
    raw = os.environ.get(key, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise ValueError(f"{key} must be an integer, got {raw!r}") from None


def load_settings(env_path: str = ".env") -> Settings:
    for key in _ENV_KEYS:
        os.environ.pop(key, None)
    load_dotenv(env_path, override=True)
    digest_time = os.environ.get("DIGEST_TIME", "07:00")
    if not _TIME_RE.match(digest_time):
        raise ValueError(f"DIGEST_TIME must be HH:MM, got {digest_time!r}")
    raw = os.environ.get("WATCHLIST", "")
    watchlist = tuple(p.strip() for p in raw.split(",") if p.strip())
    retention_days = _env_int("RETENTION_DAYS", 0)
    if retention_days < 0:
        raise ValueError(f"RETENTION_DAYS must be >= 0, got {retention_days}")
    return Settings(
        discord_token=os.environ.get("DISCORD_BOT_TOKEN", ""),
        digest_channel_id=_env_int("DIGEST_CHANNEL_ID", 0),
        digest_time=digest_time,
        model=os.environ.get("MODEL", "qwen2.5:7b"),
        watchlist=watchlist,
        github_token=os.environ.get("GITHUB_TOKEN", "").strip() or None,
        owner_id=_env_int("DISCORD_OWNER_ID", None),
        ollama_url=os.environ.get("OLLAMA_URL", "").strip().rstrip("/") or "http://localhost:11434",
        db_path=os.environ.get("DEVPULSE_DB", "").strip() or "devpulse.db",
        retention_days=retention_days,
    )
