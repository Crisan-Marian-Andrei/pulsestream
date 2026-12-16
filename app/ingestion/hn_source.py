from datetime import datetime, timezone

from app.ingestion.base import RawItem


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
