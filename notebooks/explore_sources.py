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