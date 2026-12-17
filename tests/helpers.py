from datetime import datetime


def make_item(keyword_id, external_id, content,
              published_at=datetime(2026, 1, 1), source="reddit"):
    return {
        "keyword_id": keyword_id,
        "source": source,
        "external_id": external_id,
        "content": content,
        "url": "http://example.com",
        "published_at": published_at,
    }
