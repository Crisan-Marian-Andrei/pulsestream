import pytest

from app.ingestion.registry import get_sources
from app.ingestion.hn_source import HackerNewsSource
from app.ingestion.rss_source import RssNewsSource


def test_get_sources_known_names():
    sources = get_sources(["google_news", "hackernews"])
    assert len(sources) == 2
    assert isinstance(sources[0], RssNewsSource)
    assert isinstance(sources[1], HackerNewsSource)


def test_get_sources_unknown_name():
    with pytest.raises(ValueError):
        get_sources(["reddit"])