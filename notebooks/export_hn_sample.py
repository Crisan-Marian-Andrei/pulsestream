import csv
from pathlib import Path
from datetime import datetime, timedelta, timezone

from app.ingestion.hn_source import HackerNewsSource
from app.preprocessing.cleaner import clean_text

KEYWORDS = ['tesla', 'openai', 'nvidia', 'apple',]
DAYS = 7
OUT = Path("notebooks/data/hn_sample.csv")

rows = []
source = HackerNewsSource()
since = datetime.now(timezone.utc) - timedelta(days=DAYS)

for keyword in KEYWORDS:
    items = source.fetch(keyword, since=since)
    print(f"Got {len(items)} items for {keyword}")

    relevant = []
    for item in items:
        if keyword.lower() in item.title.lower()\
                or keyword.lower() in item.text.lower():
            relevant.append(item)
    print(f"{len(relevant)} relevant")

    comments = [item for item in relevant if item.body]
    stories = [item for item in relevant if not item.body]

    for item in comments[:30] + stories[:10]:
        text = clean_text(item.text)
        if not text:
            continue

        rows.append([item.source,
                     text,
                     keyword,
                     item.external_id,
                     item.published_at.isoformat()])


OUT.parent.mkdir(parents=True, exist_ok=True)

with open(OUT, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["source", "text", "keyword", "external_id", "published_at"])
    writer.writerows(rows)

print(f"Wrote {len(rows)} rows to {OUT}")
