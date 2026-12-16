import csv
from pathlib import Path
from datetime import datetime, timedelta, timezone

from app.ingestion.rss_source import RssNewsSource


KEYWORDS = ['tesla', 'openai', 'nvidia', 'apple',]
PER_KEYWORD = 40
DAYS = 7
OUT = Path("notebooks/data/news_sample.csv")

rows = []
source = RssNewsSource()
since = datetime.now(timezone.utc) - timedelta(days=DAYS)

for keyword in KEYWORDS:
    items = source.fetch(keyword, since=since)
    print(f"Got {len(items)} items for {keyword}")

    relevant = []
    for item in items:
        if keyword.lower() in item.text.lower():
            relevant.append(item)
    print(f"{len(relevant)} relevant")

    for item in relevant[:PER_KEYWORD]:
        rows.append([item.source,
                     item.text,
                     keyword,
                     item.external_id,
                     item.published_at.isoformat()])


OUT.parent.mkdir(parents=True, exist_ok=True)

with open(OUT, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["source", "text", "keyword", "external_id", "published_at"])
    writer.writerows(rows)

print(f"Wrote {len(rows)} rows to {OUT}")
