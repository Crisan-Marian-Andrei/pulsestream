import json
from datetime import datetime, timezone

from app.ingestion.base import RawItem
from app.ingestion.hn_source import unix_to_utc, item_url, parse_hits


def load_fixture(name: str) -> dict:
    with open(f"tests/fixtures/{name}", encoding="utf-8") as f:
        return json.load(f)


def test_unix_to_utc():
    assert unix_to_utc(1796663858) == datetime(
        2026,
        12,
        7,
        17,
        17,
        38,
        tzinfo=timezone.utc,
    )


def test_item_url():
    assert item_url("123") == "https://news.ycombinator.com/item?id=123"


def test_parse_hits_stories_returns_items():
    items = parse_hits(load_fixture("hn_stories_sample.json"))
    assert len(items) > 0

    for item in items:
        assert isinstance(item, RawItem)


def test_parse_hits_stories_fields():
    items = parse_hits(load_fixture("hn_stories_sample.json"))
    for item in items:
        assert item.source == "hackernews"
        assert item.published_at.tzinfo == timezone.utc
        assert item.title


def test_parse_hits_comments_fields():
    items = parse_hits(load_fixture("hn_comments_sample.json"))
    for item in items:
        assert item.url.startswith("https://news.ycombinator.com/item?id=")
        assert item.body


def test_parse_hits_skips_hit_without_date():
    full = parse_hits(load_fixture("hn_stories_sample.json"))
    missing = parse_hits(load_fixture("hn_stories_missing_date.json"))
    assert len(missing) == len(full) - 1