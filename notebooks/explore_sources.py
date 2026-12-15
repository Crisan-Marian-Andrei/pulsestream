import json

import requests
import feedparser

url = "https://news.google.com/rss/search?q=tesla&hl=en-US&gl=US&ceid=US:en"
response = requests.get(url, timeout = 10)
if response.status_code == 200:
    print(response.text[:500])
    f = open("../tests/fixtures/google_news_sample.xml", "w", encoding="utf-8")
    f.write(response.text)
    f.close()

    feed = feedparser.parse(response.text)
    entry = feed.entries[0]

    print(f"Keys: {list(entry.keys())}")
    print(f"Title: {entry.title}")
    print(f"Link: {entry.link}")
    print(f"Id: {entry.id}")
    print(f"Published: {entry.published}")
    print(f"Published parsed: {entry.published_parsed}")
    print(f"Type of published_parsed: {type(entry.published_parsed)}")
    print(f"Summary: {entry.summary}")
    print(f"Source: {entry.source}")
    print(f"Author: {entry.get('author')}")
    print()

    for e in feed.entries[:4]:
        print(f"{e.title} | {e.published} | {e.id}")

else:
    print(f"Request failed: {response.status_code}")

url = "https://hn.algolia.com/api/v1/search_by_date"
params = {"query": "tesla", "tags": "story", "hitsPerPage": 20}

response = requests.get(url, params = params, timeout = 10)

if response.status_code == 200:
    data = response.json()

    f = open("../tests/fixtures/hn_stories_sample.json", "w", encoding="utf-8")
    json.dump(data, f, indent = 2)
    f.close()

    print(f"Number of results:  {len(data['hits'])}")

    hit = data['hits'][0]
    print(f"First stories keys: {list(hit.keys())}")
    print(f"objectID: {hit['objectID']} (type: {type(hit['objectID'])})")
    print(f"Title: {hit.get('title')}")
    print(f"URL: {hit.get('url')}")
    print(f"Story text: {hit.get('story_text')}")
    print(f"Author: {hit.get('author')}")
    print(f"Created at: {hit.get('created_at')}")
    print(f"Created at (unix): {hit.get('created_at_i')}")
    print()

    for h in data['hits'][:5]:
        print(
            f"{h['objectID']} | {h.get('title')} | url: {bool(h.get('url'))} | text: {bool(h.get('story_text'))}")
else:
    print(f"Request failed: {response.status_code}")

print()

params = {"query": "tesla", "tags": "comment", "hitsPerPage": 20}
response = requests.get(url, params=params, timeout=10)

if response.status_code == 200:
    data = response.json()
    f = open("../tests/fixtures/hn_comments_sample.json", "w", encoding="utf-8")
    json.dump(data, f, indent=2)
    f.close()

    print(f"Number of comments: {len(data['hits'])}")

    hit = data['hits'][0]
    print(f"First comment keys: {list(hit.keys())}")
    print(f"objectID: {hit['objectID']}")
    print(f"Title: {hit.get('title')}")
    print(f"Comment text: {hit.get('comment_text')}")
    print(f"Story title: {hit.get('story_title')}")
    print(f"Story URL: {hit.get('story_url')}")
    print(f"Parent id: {hit.get('parent_id')}")
    print(f"Author: {hit.get('author')}")
    print(f"Created at (unix): {hit.get('created_at_i')}")
else:
    print(f"Request failed: {response.status_code}")