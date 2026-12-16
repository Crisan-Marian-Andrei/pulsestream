# Source exploration notes
 
Exploration script: `notebooks/explore_sources.py`
Fixtures: `tests/fixtures/google_news_sample.xml`, `tests/fixtures/hn_stories_sample.json`, `tests/fixtures/hn_comments_sample.json`
 
## Field mapping
 
| Field (RawItem) | Google News RSS | Hacker News story | Hacker News comment |
| --- | --- | --- | --- |
| source | `"google_news"` | `"hackernews"` | `"hackernews"` |
| external_id | `entry.id` (long, stable opaque string) | `hit["objectID"]` (string, e.g. `"50795810"`) | `hit["objectID"]` (string) |
| url | `entry.link` (Google News redirect link) | `hit.get("url")`; if missing, `https://news.ycombinator.com/item?id=<objectID>` | `https://news.ycombinator.com/item?id=<objectID>` (comments have no URL of their own) |
| title | `entry.title`, strip trailing `" - " + entry.source.title` | `hit["title"]` | none: use `hit["story_title"]` (title of the parent story) |
| body | none: `entry.summary` is NOT the article text; use the title | `hit.get("story_text")` (only for Ask/Show HN text posts; usually missing) | `hit["comment_text"]`, after HTML cleaning |
| author | `entry.source.title` (publisher, e.g. "Reuters") | `hit["author"]` (HN username) | `hit["author"]` |
| published_at | `entry.published_parsed` (`time.struct_time`, UTC) | `hit["created_at_i"]` (Unix timestamp, int) | `hit["created_at_i"]` |
 
## Google News RSS — observations
 
- Request: `https://news.google.com/rss/search` with params `q`, `hl=en-US`, `gl=US`, `ceid=US:en`. RSS 2.0, status 200.
- Entry keys: `title`, `title_detail`, `links`, `link`, `id`, `guidislink`, `published`, `published_parsed`, `summary`, `summary_detail`, `source`.
- **`summary` is an HTML `<ol>` of related headlines from other outlets** (Reuters, WSJ, Axios, CNN, CNBC...), not the article body. Using it as text would mix several articles into one.
- **No article text is available, only the headline.** Sentiment for news is computed on the title.
- Every title ends with `" - <Publisher>"`. Strip it by checking the suffix against `entry.source.title`, not by splitting on the last `" - "`.
- Some publishers end the title with a tagline instead of their source name (e.g. source `WHDH`, title ending in `" - Boston News, Weather, Sports"`), so `strip_publisher` leaves the suffix in place. Rare; accepted, not worth a more aggressive strip that could cut real titles containing `" - "`.
- Search results can include items whose title does not contain the keyword (e.g. "Stocks making the biggest moves midday: Sandisk, CrowdStrike..." for "tesla"); the match is probably in the article text, which the feed does not give us. Same relevance issue as Hacker News, so the keyword filter should live in the pipeline, for all sources.
- `entry.source` is a dict: `{'href': 'https://www.reuters.com', 'title': 'Reuters'}`. `entry.get('author')` is `None`.
- `published_parsed` is a `time.struct_time` in UTC; convert with `calendar.timegm` or `datetime(*t[:6], tzinfo=timezone.utc)`.
- The same story appears from several publishers with different ids. Not technical duplicates, kept.
- The feed's copyright line limits use to personal, non-commercial feed readers. OK for a university project; keep outlet RSS feeds (BBC, The Guardian, The Verge) as a fallback.
- Keyword `apple` checked (2026-12-16): the first 25 of 106 results from the last 7 days were all about Apple Inc. (Mac, iOS, iPhone, CEO, Apple Watch), none about the fruit or other companies, so we keep `apple` as the search term.
 
## Hacker News — observations
 
- Request: `https://hn.algolia.com/api/v1/search_by_date` with params `query`, `tags` (`story` or `comment`), `hitsPerPage`. Returns JSON; results are in `data["hits"]`. No API key needed.
- Story keys: `_highlightResult`, `_tags`, `author`, `created_at`, `created_at_i`, `num_comments`, `objectID`, `points`, `story_id`, `title`, `updated_at`, `url`.
- Comment keys: `_highlightResult`, `_tags`, `author`, `comment_text`, `created_at`, `created_at_i`, `objectID`, `parent_id`, `story_id`, `story_title`, `story_url`, `updated_at`.
- `objectID` is a **string**, not an int.
- **Dates:** `created_at` is ISO text (`2026-12-07T14:44:03Z`); `created_at_i` is a Unix timestamp. Use `created_at_i` with `datetime.fromtimestamp(ts, tz=timezone.utc)`.
- **Stories are mostly link posts:** all 5 sampled had a `url` and no text. The `story_text` key is not even present on link posts, so always use `.get()`. For stories, sentiment runs on the title, like news.
- **Comments are the richest text** for sentiment: full sentences and opinions.
- **`comment_text` contains HTML:** entities (`&#x27;` = `'`, `&#x2F;` = `/`) and `<p>` tags between paragraphs. It needs cleaning (BeautifulSoup `get_text()` also decodes the entities). Replace `<p>` with a space or newline so paragraphs don't stick together.
- Comments have no `title`; `story_title` and `story_url` give the context of the discussion. `parent_id` points to the parent comment or story.
- **Relevance noise:** search also matches hits where the keyword is not in the title (e.g. "Show HN: Azure integration platform in Terraform..." for "tesla"). Consider keeping only hits whose title or text actually contains the keyword.
- Extra fields that could be useful later: `points` and `num_comments` (engagement, for weighting or "top mentions").
