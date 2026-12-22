from __future__ import annotations

import os
import re
from dataclasses import dataclass

from dotenv import dotenv_values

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


def _env_int(env: dict[str, str], key: str, default: int | None) -> int | None:
    raw = env.get(key, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise ValueError(f"{key} must be an integer, got {raw!r}") from None


def _read_env(env_path: str) -> dict[str, str]:
    """Values from the .env file, overridden by real environment variables.

    os.environ is not modified, so a process (container, systemd unit) that sets
    the variables directly works without a .env file.
    """
    env = {k: v for k, v in dotenv_values(env_path).items() if k in _ENV_KEYS and v is not None}
    env.update({k: os.environ[k] for k in _ENV_KEYS if k in os.environ})
    return env


def load_settings(env_path: str = ".env") -> Settings:
    env = _read_env(env_path)
    token = env.get("DISCORD_BOT_TOKEN", "").strip()
    if not token:
        raise ValueError("DISCORD_BOT_TOKEN is required")
    channel_id = _env_int(env, "DIGEST_CHANNEL_ID", None)
    if not channel_id:
        raise ValueError("DIGEST_CHANNEL_ID is required (the channel the digest posts to)")
    digest_time = env.get("DIGEST_TIME", "").strip() or "07:00"
    if not _TIME_RE.match(digest_time):
        raise ValueError(f"DIGEST_TIME must be HH:MM, got {digest_time!r}")
    raw = env.get("WATCHLIST", "")
    watchlist = tuple(p.strip() for p in raw.split(",") if p.strip())
    retention_days = _env_int(env, "RETENTION_DAYS", 0)
    if retention_days < 0:
        raise ValueError(f"RETENTION_DAYS must be >= 0, got {retention_days}")
    return Settings(
        discord_token=token,
        digest_channel_id=channel_id,
        digest_time=digest_time,
        model=env.get("MODEL", "").strip() or "qwen2.5:7b",
        watchlist=watchlist,
        github_token=env.get("GITHUB_TOKEN", "").strip() or None,
        owner_id=_env_int(env, "DISCORD_OWNER_ID", None),
        ollama_url=env.get("OLLAMA_URL", "").strip().rstrip("/") or "http://localhost:11434",
        db_path=env.get("DEVPULSE_DB", "").strip() or "devpulse.db",
        retention_days=retention_days,
    )
