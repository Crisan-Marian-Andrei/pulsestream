from app.ingestion.base import BaseSource
from app.ingestion.hn_source import HackerNewsSource
from app.ingestion.rss_source import RssNewsSource


SOURCES = {
    "google_news": RssNewsSource,
    "hackernews": HackerNewsSource,
}


def get_sources(names: list[str]) -> list[BaseSource]:
    result = []

    for name in names:
        if name not in SOURCES:
            raise ValueError(f"Unknown source: {name}")
        result.append(SOURCES[name]())

    return result