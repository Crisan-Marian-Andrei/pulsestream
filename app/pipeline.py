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