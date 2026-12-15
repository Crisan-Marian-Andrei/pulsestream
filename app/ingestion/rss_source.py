import time
from datetime import datetime, timezone

import feedparser
import requests

from app.ingestion.base import RawItem, BaseSource


def strip_publisher(title: str, publisher: str) -> str:
    suffix = " - " + publisher
    if title.endswith(suffix):
        title = title[: -len(suffix)]
    return title


def to_utc_datetime(t: time.struct_time) -> datetime:
    yr, mon, day, ho, mi, sec = t[:6]
    return datetime(
        year=yr,
        month=mon,
        day=day,
        hour=ho,
        minute=mi,
        second=sec,
        tzinfo=timezone.utc
    )


def parse_feed(xml_txt: str) -> list[RawItem]:
    feed = feedparser.parse(xml_txt)
    items = []

    for entry in feed.entries:
        external_id = entry.get("id")
        url = entry.get("link")
        author = entry.get("source", {}).get("title", "")
        raw_title = entry.get("title")
        published = entry.get("published_parsed")

        if not external_id or not raw_title or not published:
            continue

        published_at = to_utc_datetime(published)
        title = strip_publisher(raw_title, author)

        items.append(RawItem(
            source="google_news",
            external_id=external_id,
            url=url,
            author=author,
            title=title,
            published_at=published_at,
        ))

    return items


class RssNewsSource(BaseSource):
    name = "google_news"

    def download(self, keyword: str) -> str:
        params = {"q": keyword,
                  "hl": "en-US",
                  "gl": "US",
                  "ceid": "US:en",
                  }
        response = requests.get(
            url="https://news.google.com/rss/search",
            params=params,
            timeout=10
        )

        response.raise_for_status()

        return response.text


    def fetch(self, keyword: str, since: datetime) -> list[RawItem]:
        xml_text = self.download(keyword)

        parsed = parse_feed(xml_text)

        items = []
        for item in parsed:
            if item.published_at > since:
                items.append(item)

        return items