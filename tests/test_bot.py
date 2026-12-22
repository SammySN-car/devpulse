from datetime import datetime

from devpulse.bot import (
    _first_ready,
    build_run_digest,
    can_refresh,
    cmd_dig,
    cmd_releases,
    cmd_sleeper,
    cmd_status,
    safe_run,
    seconds_until,
)
from devpulse.models import Item, Judgment, utcnow_iso
from devpulse.settings import Settings
from devpulse.store import Store


def _seed(store, title="carol/sleeper", quality=9, pct=0.2, source="github_rising"):
    store.insert_items([Item(url=f"https://x/{title}", title=title, source=source,
                             engagement=10, context="fastapi related",
                             fetched_at="2026-10-03T00:00:00+00:00", engagement_pct=pct)])
    h, _item = store.items_missing_judgment()[-1]
    store.save_judgment(Judgment(url_hash=h, relevance=8, quality=quality,
                                 verdict="underrated gem. yes", model="m",
                                 prompt_version="v3.1",
                                 judged_at=utcnow_iso()))


def _store():
    s = Store()
    s.init_schema()
    return s


def test_can_refresh_owner_only():
    assert can_refresh(7, 7) is True
    assert can_refresh(8, 7) is False
    assert can_refresh(8, None) is False


def test_seconds_until_rolls_over_to_next_day():
    assert seconds_until("07:00", datetime(2026, 10, 3, 6, 0)) == 3600.0
    assert seconds_until("07:00", datetime(2026, 10, 3, 8, 0)) == 23 * 3600.0
    assert seconds_until("07:00", datetime(2026, 10, 3, 7, 0)) == 86400.0


def test_commands_read_store():
    s = _store()
    _seed(s)
    assert "carol/sleeper" in cmd_sleeper(s)
    assert "q 9" in cmd_sleeper(s)
    assert "carol/sleeper" in cmd_dig(s, "fastapi")
    assert "no stored verdicts" in cmd_dig(s, "quantum")
    assert "no new watchlist releases" in cmd_releases(s)
    assert "no digest runs yet" in cmd_status(s)
    s.record_digest(10, 5, None)
    assert "10 scanned, 5 judged" in cmd_status(s)


def test_cmd_releases_appends_release_url():
    s = _store()
    url = "https://github.com/langchain-ai/langchain/releases/tag/v1.2.3"
    s.insert_items([Item(url=url, title="langchain v1.2.3", source="github_release",
                         engagement=500, context="release notes",
                         fetched_at="2026-10-03T00:00:00+00:00")])
    out = cmd_releases(s)
    assert "recent releases:" in out
    assert "langchain v1.2.3" in out
    assert url in out
    assert f"- langchain v1.2.3 {url}" in out


def test_safe_run_never_raises():
    def boom():
        raise RuntimeError("ollama down")

    assert safe_run(boom) == "daily run skipped: ollama down"
    assert safe_run(lambda: "ok") == "ok"


def test_first_ready_transitions_once():
    state: dict[str, bool] = {}
    assert _first_ready(state) is True
    assert _first_ready(state) is False


def test_build_run_digest_composes_full_message():
    s = _store()
    settings = Settings(discord_token="t", digest_channel_id=1,
                        watchlist=("a/b",), model="qwen2.5:7b")

    class FakeJudge:
        def judge(self, item):
            return (8, 9, "actually useful. yes")

        def unload(self):
            pass

    run = build_run_digest(
        settings, s,
        collectors=[lambda: [Item(url="https://x/y", title="alice/tool",
                                  source="github_rising", engagement=50,
                                  context="c", fetched_at="2026-10-03T00:00:00+00:00")]],
        judge_factory=FakeJudge,
        free_ram=lambda: 9999,
    )
    msg = run()
    assert "DevPulse Daily -" in msg
    assert "TOP 5 FOR YOU" in msg and "alice/tool" in msg
    assert "on-device" in msg


def test_build_run_digest_ranks_by_relevance_then_quality():
    s = _store()
    settings = Settings(discord_token="t", digest_channel_id=1,
                        watchlist=("a/b",), model="qwen2.5:7b")

    class RankedJudge:
        def judge(self, item):
            table = {"rank-low": (3, 9), "rank-mid": (7, 7),
                     "rank-tie": (7, 9), "rank-high": (9, 8)}
            rel, qual = table[item.title]
            return (rel, qual, "verdict. yes")

        def unload(self):
            pass

    def scramble():
        return [Item(url=f"https://x/{t}", title=t, source="github_rising",
                     engagement=10, context="c",
                     fetched_at="2026-10-03T00:00:00+00:00")
                for t in ("rank-low", "rank-mid", "rank-tie", "rank-high")]

    run = build_run_digest(settings, s, collectors=[scramble],
                           judge_factory=RankedJudge,
                           free_ram=lambda: 9999)
    msg = run()
    order = [msg.index(t)
             for t in ("rank-high", "rank-tie", "rank-mid", "rank-low")]
    assert order == sorted(order)


def test_release_stays_out_of_top_but_appears_in_releases():
    s = _store()
    settings = Settings(discord_token="t", digest_channel_id=1,
                        watchlist=("a/b",), model="qwen2.5:7b")
    release_title = "ollama/ollama v9.9"

    class ReleaseJudge:
        def judge(self, item):
            if item.source == "github_release":
                return (10, 10, "shipped. yes")
            return (8, 8, "useful. yes")

        def unload(self):
            pass

    def collect():
        items = [Item(url=f"https://x/reg-{n}", title=f"reg-{n}", source="github_rising",
                      engagement=10 * n, context="c",
                      fetched_at="2026-10-03T00:00:00+00:00")
                 for n in range(1, 7)]
        items.append(Item(url="https://x/rel", title=release_title, source="github_release",
                          engagement=500, context="v9.9",
                          fetched_at="2026-10-03T00:00:00+00:00"))
        return items

    run = build_run_digest(settings, s, collectors=[collect],
                           judge_factory=ReleaseJudge,
                           free_ram=lambda: 9999)
    msg = run()
    assert release_title in msg
    assert s.items_missing_judgment() == []  # release left the pending state
    assert msg.index("NEW RELEASES") < msg.index(release_title)


def test_cmd_dig_validates_topic():
    s = _store()
    _seed(s)
    assert "give a topic" in cmd_dig(s, "   ")
    assert "too long" in cmd_dig(s, "x" * 101)
    assert "carol/sleeper" in cmd_dig(s, "  fastapi  ")


def test_cmd_status_with_health_adds_store_counts_and_judge_line():
    s = _store()
    _seed(s)
    out = cmd_status(s, judge_health=lambda: "judge ok (m)")
    assert out.startswith("no digest runs yet")
    assert "1 items, 1 judged, 0 pending" in out
    assert out.endswith("judge ok (m)")


def test_build_run_digest_prunes_when_retention_set():
    s = _store()
    old = Item(url="https://x/old", title="old", source="hackernews", engagement=1,
               context="c", fetched_at="2020-01-01T00:00:00+00:00")
    s.insert_items([old])
    settings = Settings(discord_token="t", digest_channel_id=1, retention_days=30)

    class _NoJudge:
        def judge(self, item):
            return None

        def unload(self):
            pass

    run = build_run_digest(settings, s, collectors=[], judge_factory=_NoJudge,
                           free_ram=lambda: 10_000)
    run()
    assert s.counts()["items"] == 0


def test_second_digest_does_not_repost_items_or_releases():
    s = _store()
    settings = Settings(discord_token="t", digest_channel_id=1)

    class Judge:
        def judge(self, item):
            return (8, 9, "useful. yes")

        def unload(self):
            pass

    def collect():
        return [
            Item(url="https://x/tool", title="alice/tool", source="github_rising",
                 engagement=50, context="c", fetched_at=utcnow_iso()),
            Item(url="https://x/rel", title="ollama/ollama v9.9", source="github_release",
                 engagement=1, context="notes", fetched_at=utcnow_iso()),
        ]

    run = build_run_digest(settings, s, collectors=[collect], judge_factory=Judge,
                           free_ram=lambda: 9999)
    first = run()
    assert "alice/tool" in first and "ollama/ollama v9.9" in first
    second = run()  # same items collected again: nothing new to report
    assert "alice/tool" not in second
    assert "ollama/ollama v9.9" not in second
    assert second.startswith("no new items worth your time today")


def test_run_exclusive_rejects_overlapping_run():
    import threading

    from devpulse.bot import BUSY_MESSAGE, run_exclusive

    lock = threading.Lock()
    assert run_exclusive(lock, lambda: "digest", wait=False) == "digest"
    assert not lock.locked()
    with lock:  # a run is in progress
        assert run_exclusive(lock, lambda: "digest", wait=False) == BUSY_MESSAGE
    assert run_exclusive(lock, lambda: 1 / 0, wait=True).startswith("daily run skipped")
    assert not lock.locked()


def test_post_digest_survives_send_failure_and_missing_channel():
    import asyncio

    import discord

    from devpulse.bot import post_digest

    class _Resp:
        status = 403
        reason = "Forbidden"

    class BrokenChannel:
        async def send(self, msg):
            raise discord.Forbidden(_Resp(), "missing permissions")

    class FakeClient:
        def __init__(self, channel):
            self.channel = channel

        def get_channel(self, cid):
            return self.channel

        async def fetch_channel(self, cid):
            raise discord.NotFound(_Resp(), "unknown channel")

    assert asyncio.run(post_digest(FakeClient(BrokenChannel()), 1, "x")) is False
    assert asyncio.run(post_digest(FakeClient(None), 1, "x")) is False

    sent = []

    class OkChannel:
        async def send(self, msg):
            sent.append(msg)

    assert asyncio.run(post_digest(FakeClient(OkChannel()), 1, "y" * 3000)) is True
    assert len(sent[0]) == 1999


def test_bot_never_pings_from_item_text():
    from devpulse.bot import build_bot

    bot = build_bot(Settings(discord_token="t", digest_channel_id=1), _store(), lambda: "x")
    mentions = bot.allowed_mentions
    assert not mentions.everyone and not mentions.roles and not mentions.users
