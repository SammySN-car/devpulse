from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass
class Item:
    url: str
    title: str
    source: str
    engagement: int
    context: str
    fetched_at: str
    engagement_pct: float = 0.0


@dataclass
class Judgment:
    url_hash: str
    relevance: int
    quality: int
    verdict: str
    model: str
    prompt_version: str
    status: str = "ok"
    judged_at: str = ""


def as_int(value: object) -> int:
    """Best-effort count from an API field; anything unparseable counts as 0."""
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def utcnow_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
