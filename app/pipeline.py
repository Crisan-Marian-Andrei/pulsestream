from datetime import datetime

from app.preprocessing.cleaner import clean_text, detect_language


def to_document(item, keyword_id, content):
    return {
        "keyword_id": keyword_id,
        "source": item.source,
        "external_id": item.external_id,
        "content": content,
        "url": item.url,
        "title": item.title,
        "author": item.author,
        "published_at": item.published_at,
    }


class Pipeline:
    def __init__(self, sources, analyzer, document_repo, sentiment_repo, run_repo):
        self.sources = sources
        self.analyzer = analyzer
        self.document_repo = document_repo
        self.sentiment_repo = sentiment_repo
        self.run_repo = run_repo

    def collect(self, keyword: str, keyword_id: int, since: datetime):
        fetched = 0
        documents = []

        for source in self.sources:
            items = source.fetch(keyword, since)
            fetched += len(items)

            for item in items:
                content = clean_text(item.text)
                if not content:
                    continue

                if keyword.lower() not in item.title.lower() and\
                    keyword.lower() not in content.lower():
                    continue

                if detect_language(content) not in ["en", "unknown"]:
                    continue

                documents.append(to_document(item, keyword_id, content))

        return fetched, documents