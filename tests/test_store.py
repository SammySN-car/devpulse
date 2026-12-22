import threading

from devpulse.models import Item, Judgment, utcnow_iso
from devpulse.store import Store


def _item(url, source="hackernews", engagement=100, pct=0.0, title="t"):
    return Item(url=url, title=title, source=source, engagement=engagement,
                context="c", fetched_at="2026-10-03T00:00:00+00:00", engagement_pct=pct)


def _judge(store, quality, relevance=7, verdict="v"):
    _h, item = store.items_missing_judgment()[0]
    store.save_judgment(Judgment(url_hash=_h, relevance=relevance, quality=quality,
                                 verdict=verdict, model="qwen2.5:7b", prompt_version="v3.1",
                                 judged_at=utcnow_iso()))
    return item


def test_insert_is_idempotent_and_pending_reflects_judgments():
    s = Store()
    s.init_schema()
    s.insert_items([_item("https://a.example/x"), _item("https://a.example/x?utm_source=z")])
    pending = s.items_missing_judgment()
    assert len(pending) == 1
    h, item = pending[0]
    assert item.title == "t"
    s.save_judgment(Judgment(url_hash=h, relevance=8, quality=8, verdict="v",
                             model="qwen2.5:7b", prompt_version="v3.1",
                             judged_at="2026-10-03T00:01:00+00:00"))
    assert s.items_missing_judgment() == []
    s.insert_items([_item("https://a.example/x")])
    assert s.items_missing_judgment() == []


def test_sleepers_apply_gate_and_order():
    s = Store()
    s.init_schema()
    s.insert_items([
        _item("https://a/1", engagement=5, pct=0.1, title="best"),
        _item("https://a/2", engagement=5, pct=0.1, title="ok"),
        _item("https://a/3", engagement=5, pct=0.9, title="hyped"),
        _item("https://a/4", engagement=5, pct=0.1, title="mediocre"),
        _item("https://a/rel", source="github_release", pct=0.0, title="release"),
    ])
    for quality in (7, 9, 9, 6, 8):
        _judge(s, quality)
    titles = [it.title for it, _j in s.sleepers()]
    assert titles == ["ok", "best"]  # q9 first; q6 below gate; pct 0.9 excluded; release excluded
    assert all(j.quality >= 7 for _it, j in s.sleepers())


def test_sleepers_pick_argmax_of_formula_not_quality_desc():
    s = Store()
    s.init_schema()
    s.insert_items([
        _item("https://a/A", pct=0.40, title="A"),  # q10 * (1 - 0.40) = 6.0
        _item("https://a/B", pct=0.0, title="B"),   # q8  * (1 - 0.00) = 8.0
    ])
    _judge(s, 10, relevance=8)  # A: highest quality, but low formula score
    _judge(s, 8, relevance=8)   # B: lower quality, highest formula score
    rows = s.sleepers()
    assert len(rows) == 2  # both pass the gate
    assert rows[0][0].title == "B"


def test_releases_search_and_digest_log():
    s = Store()
    s.init_schema()
    s.insert_items([
        _item("https://a/rel", source="github_release", title="ollama v0.5"),
        _item("https://a/post", source="devto", title="FastAPI caching guide"),
    ])
    assert [i.title for i in s.releases()] == ["ollama v0.5"]
    _judge(s, 8)
    assert len(s.search("fastapi")) == 1
    assert s.last_digest() is None
    s.record_digest(42, 18, None)
    row = s.last_digest()
    assert row is not None and row[1] == 42 and row[3] is None


def test_cross_thread_write_and_read_round_trips(tmp_path):
    store = Store(str(tmp_path / "threaded.db"))
    store.init_schema()
    errors: list[Exception] = []

    def worker() -> None:
        try:
            store.insert_items([_item("https://a/thread", title="from worker")])
            pending = store.items_missing_judgment()
            h, item = pending[0]
            store.save_judgment(Judgment(url_hash=h, relevance=8, quality=8,
                                         verdict="v", model="m", prompt_version="v3.1",
                                         judged_at=utcnow_iso()))
            rows = store.judged_rows()
            assert [it.title for it, _j in rows] == ["from worker"]
        except Exception as exc:
            errors.append(exc)

    t = threading.Thread(target=worker)
    t.start()
    t.join()
    assert errors == []
    assert [it.title for it, _j in store.judged_rows()] == ["from worker"]


def test_concurrent_writers_have_exact_row_count(tmp_path):
    store = Store(str(tmp_path / "shared.db"))
    store.init_schema()
    per_writer = 25
    errors: list[Exception] = []

    def writer(tag: str) -> None:
        try:
            for i in range(per_writer):
                store.insert_items([_item(f"https://w/{tag}/{i}", title=f"{tag}-{i}")])
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=writer, args=(tag,)) for tag in ("a", "b")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    total = store.conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    assert total == 2 * per_writer


def test_init_schema_creates_lookup_indexes():
    s = Store()
    s.init_schema()
    names = {r[0] for r in s.conn.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    assert {"idx_judgments_judged_at", "idx_items_source_fetched"} <= names
    s.init_schema()  # idempotent


def test_search_treats_like_wildcards_literally_and_limits():
    s = Store()
    s.init_schema()
    s.insert_items([_item("https://a/1", title="100% coverage"),
                    _item("https://a/2", title="snake_case tips"),
                    _item("https://a/3", title="snakeXcase")])
    for _ in range(3):
        _judge(s, 8)
    assert [it.title for it, _j in s.search("100%")] == ["100% coverage"]
    assert [it.title for it, _j in s.search("snake_case")] == ["snake_case tips"]
    assert len(s.search("a", limit=2)) == 2


def test_counts_reports_items_judged_pending():
    s = Store()
    s.init_schema()
    assert s.counts() == {"items": 0, "judged": 0, "pending": 0}
    s.insert_items([_item("https://a/1"), _item("https://a/2")])
    _judge(s, 8)
    assert s.counts() == {"items": 2, "judged": 1, "pending": 1}


def test_prune_removes_old_items_and_their_judgments():
    s = Store()
    s.init_schema()
    old = _item("https://a/old")
    old.fetched_at = "2020-01-01T00:00:00+00:00"
    fresh = _item("https://a/fresh")
    fresh.fetched_at = utcnow_iso()
    s.insert_items([old, fresh])
    _judge(s, 8)
    _judge(s, 8)
    s.record_digest(2, 2, None)
    assert s.prune(30) == 1
    assert s.counts() == {"items": 1, "judged": 1, "pending": 0}
    assert s.last_digest() is not None
    assert s.prune(30) == 0
