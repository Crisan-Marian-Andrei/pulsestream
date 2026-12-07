# Source exploration notes

Exploration script: `notebooks/explore_sources.py`
Fixtures: `tests/fixtures/google_news_sample.xml`

## Field mapping

| Field (RawItem) | Google News RSS | Hacker News |
| --- | --- | --- |
| source | `"google_news"` (constant) | |
| external_id | `entry.id` (long, stable opaque string) | |
| url | `entry.link` (Google News redirect link, not the original article URL) | |
| title | `entry.title`, strip the trailing `" - " + entry.source.title` | |
| body | none: `entry.summary` is NOT the article text (see below); use the title | |
| author | `entry.source.title` (publisher name, e.g. "WSJ"); `entry.author` does not exist | |
| published_at | `entry.published_parsed` (`time.struct_time`, GMT/UTC) -> convert to `datetime` with `tzinfo=timezone.utc` | |

## Google News RSS — observations

- Request: `https://news.google.com/rss/search?q=<keyword>&hl=en-US&gl=US&ceid=US:en`, status 200, RSS 2.0.
- Keys on an entry: `title`, `title_detail`, `links`, `link`, `id`, `guidislink`, `published`, `published_parsed`, `summary`, `summary_detail`, `source`.
- **`summary` is an HTML `<ol>` of related headlines from other outlets** (e.g. WSJ, Investor's Business Daily, NYT) about the same story, not the article body. Using it as text would mix several articles into one.
- **Google News RSS gives no article text at all, only the headline.** Sentiment for news will be computed on the title.
- Every title ends with `" - <Publisher>"`. Strip it by checking the suffix against `entry.source.title`, not by splitting on the last `" - "` (titles can contain `" - "` themselves).
- `entry.source` is a dict: `{'href': 'https://www.wsj.com', 'title': 'WSJ'}`.
- `entry.get('author')` returns `None`.
- `published` is a string like `Mon, 07 Dec 2026 14:30:00 GMT`; `published_parsed` is a `time.struct_time` in UTC.
- The same story appears from several publishers with different ids. These are not technical duplicates, so they are kept.
- The feed's copyright line says it is provided for rendering in a personal, non-commercial feed reader. OK for a university project; keep outlet RSS feeds (e.g. BBC, The Guardian, The Verge) as a fallback.

## Hacker News — observations

- TODO

## Open questions

- Body for news items: leave empty or copy the cleaned title? (check with Crișan what the NLP part expects)
