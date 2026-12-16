from datetime import datetime, timezone

import requests

from app.ingestion.base import RawItem, BaseSource


def unix_to_utc(ts: int) -> datetime:
    return datetime.fromtimestamp(ts, tz=timezone.utc)


def item_url(object_id: str) -> str:
    return f"https://news.ycombinator.com/item?id={object_id}"


def parse_hits(data: dict) -> list[RawItem]:
    items = []
    for hit in data.get("hits", []):
        object_id = hit.get("objectID")
        created = hit.get("created_at_i")
        author = hit.get("author") or ""

        if not object_id or not created:
            continue

        if "comment_text" in hit:
            title = hit.get("story_title") or ""
            body = hit.get("comment_text") or ""
            url = item_url(object_id)
        else:
            title = hit.get("title") or ""
            body = hit.get("story_text") or ""
            url = hit.get("url") or item_url(object_id)

        if not title and not body:
            continue

        items.append(RawItem(
            source="hackernews",
            external_id=object_id,
            url=url,
            title=title,
            body=body,
            author=author,
            published_at=unix_to_utc(created),
        ))

    return items


class HackerNewsSource(BaseSource):
    name = "hackernews"

    def _download(self, keyword: str, tags: str, since: datetime) -> dict:
        url = "https://hn.algolia.com/api/v1/search_by_date"
        params = {
            "query": keyword,
            "tags": tags,
            "hitsPerPage": 100,
            "numericFilters": f"created_at_i>{int(since.timestamp())}",
        }

        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()

        return response.json()

    def fetch(self, keyword: str, since: datetime) -> list[RawItem]:
        stories_data = self._download(keyword, "story", since)
        comments_data = self._download(keyword, "comment", since)

        stories = parse_hits(stories_data)
        comments = parse_hits(comments_data)

        return stories + comments
