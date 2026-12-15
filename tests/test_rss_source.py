import time
from datetime import datetime, timezone

from app.ingestion.base import RawItem
from app.ingestion.rss_source import strip_publisher, to_utc_datetime, parse_feed


def load_fixture(name: str) -> str:
    with open(f"tests/fixtures/{name}", encoding="utf-8") as f:
        return f.read()


def test_strip_publisher_removes_suffix():
    assert strip_publisher("Tesla stock rises - Reuters", "Reuters") == "Tesla stock rises"


def test_strip_publisher_keeps_dash_in_middle():
    assert strip_publisher("SpaceX - Tesla merger off - WSJ", "WSJ") == "SpaceX - Tesla merger off"


def test_strip_publisher_no_suffix():
    assert strip_publisher("No suffix here", "CNN") == "No suffix here"


def test_to_utc_datetime_converts_struct_time():
    t = time.strptime("2026-12-07 16:03:51", "%Y-%m-%d %H:%M:%S")
    assert to_utc_datetime(t) == datetime(2026, 12, 7, 16, 3, 51, tzinfo=timezone.utc)


def test_parse_feed_returns_items():
    items = parse_feed(load_fixture("google_news_sample.xml"))
    assert len(items) > 0
    for item in items:
        assert isinstance(item, RawItem)


def test_parse_feed_sets_source():
    items = parse_feed(load_fixture("google_news_sample.xml"))
    for item in items:
        assert item.source == "google_news"


def test_parse_feed_dates_are_utc():
    items = parse_feed(load_fixture("google_news_sample.xml"))
    for item in items:
        assert item.published_at.tzinfo == timezone.utc


def test_parse_feed_strips_publisher():
    items = parse_feed(load_fixture("google_news_sample.xml"))
    first = items[0]
    assert not first.title.endswith(" - " + first.author)


def test_parse_feed_skips_entry_without_date():
    full = parse_feed(load_fixture("google_news_sample.xml"))
    missing = parse_feed(load_fixture("google_news_missing_date.xml"))
    assert len(missing) == len(full) - 1