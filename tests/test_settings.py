from dataclasses import FrozenInstanceError

import pytest

from devpulse.settings import Settings, load_settings


def test_parses_all_fields(tmp_path):
    env = tmp_path / ".env"
    env.write_text(
        "DISCORD_BOT_TOKEN=abc123\n"
        "DIGEST_CHANNEL_ID=42\n"
        "DIGEST_TIME=06:30\n"
        "MODEL=qwen2.5:7b\n"
        "WATCHLIST=ollama/ollama, langchain-ai/langchain\n"
        "GITHUB_TOKEN=ghp_x\n"
        "DISCORD_OWNER_ID=7\n",
        encoding="utf-8",
    )
    s = load_settings(str(env))
    assert s.discord_token == "abc123"
    assert s.digest_channel_id == 42
    assert s.digest_time == "06:30"
    assert s.model == "qwen2.5:7b"
    assert s.watchlist == ("ollama/ollama", "langchain-ai/langchain")
    assert s.github_token == "ghp_x"
    assert s.owner_id == 7


def test_empty_watchlist_and_missing_optional_tokens(tmp_path):
    env = tmp_path / ".env"
    env.write_text("DISCORD_BOT_TOKEN=t\nDIGEST_CHANNEL_ID=1\n", encoding="utf-8")
    s = load_settings(str(env))
    assert s.watchlist == ()
    assert s.github_token is None
    assert s.owner_id is None
    assert s.model == "qwen2.5:7b"
    assert s.digest_time == "07:00"


def test_rejects_malformed_digest_time(tmp_path):
    env = tmp_path / ".env"
    env.write_text("DISCORD_BOT_TOKEN=t\nDIGEST_CHANNEL_ID=1\nDIGEST_TIME=7am\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_settings(str(env))


def test_digest_time_range_validation(tmp_path):
    env = tmp_path / ".env"
    for bad in ("24:00", "07:60", "99:99", "7:00"):
        env.write_text(
            "DISCORD_BOT_TOKEN=t\nDIGEST_CHANNEL_ID=1\n" f"DIGEST_TIME={bad}\n",
            encoding="utf-8",
        )
        with pytest.raises(ValueError):
            load_settings(str(env))
    for good in ("00:00", "07:00", "23:59"):
        env.write_text(
            "DISCORD_BOT_TOKEN=t\nDIGEST_CHANNEL_ID=1\n" f"DIGEST_TIME={good}\n",
            encoding="utf-8",
        )
        assert load_settings(str(env)).digest_time == good


def test_is_frozen():
    s = Settings(discord_token="t", digest_channel_id=1)
    with pytest.raises(FrozenInstanceError):
        s.discord_token = "other"  # type: ignore[misc]


def test_new_env_defaults(tmp_path):
    env = tmp_path / ".env"
    env.write_text("DISCORD_BOT_TOKEN=t\nDIGEST_CHANNEL_ID=1\n", encoding="utf-8")
    s = load_settings(str(env))
    assert s.ollama_url == "http://localhost:11434"
    assert s.db_path == "devpulse.db"
    assert s.retention_days == 0


def test_new_env_overrides(tmp_path):
    env = tmp_path / ".env"
    env.write_text(
        "DISCORD_BOT_TOKEN=t\nDIGEST_CHANNEL_ID=1\n"
        "OLLAMA_URL=http://gpu-box:11434/\nDEVPULSE_DB=/data/dp.db\nRETENTION_DAYS=30\n",
        encoding="utf-8",
    )
    s = load_settings(str(env))
    assert s.ollama_url == "http://gpu-box:11434"
    assert s.db_path == "/data/dp.db"
    assert s.retention_days == 30


@pytest.mark.parametrize("line, key", [
    ("DIGEST_CHANNEL_ID=general", "DIGEST_CHANNEL_ID"),
    ("DISCORD_OWNER_ID=me", "DISCORD_OWNER_ID"),
    ("RETENTION_DAYS=month", "RETENTION_DAYS"),
    ("RETENTION_DAYS=-1", "RETENTION_DAYS"),
])
def test_invalid_integer_env_names_the_key(tmp_path, line, key):
    env = tmp_path / ".env"
    env.write_text(f"DISCORD_BOT_TOKEN=t\nDIGEST_CHANNEL_ID=1\n{line}\n", encoding="utf-8")
    with pytest.raises(ValueError, match=key):
        load_settings(str(env))
