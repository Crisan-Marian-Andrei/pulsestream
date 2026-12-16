from datetime import datetime

import requests.exceptions

from app.preprocessing.cleaner import clean_text, detect_language


MIN_WORDS_FOR_LANG = 6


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
            try:
                items = source.fetch(keyword, since)
            except requests.exceptions.RequestException as e:
                print(f"Error fetching from {source.name}: {e}")
                continue

            fetched += len(items)

            for item in items:
                content = clean_text(item.text)
                if not content:
                    continue

                if keyword.lower() not in item.title.lower() and\
                    keyword.lower() not in content.lower():
                    continue

                if len(content.split()) >= MIN_WORDS_FOR_LANG and detect_language(content) not in ["en", "unknown"]:
                    continue

                documents.append(to_document(item, keyword_id, content))

        return fetched, documents

    def score(self, batch_size: int = 100) -> int:
        scored = 0
        model_name = self.analyzer.model_name

        while True:
            pairs = self.document_repo.get_unscored(model_name, batch_size)

            if not pairs:
                break

            texts = []
            for pair in pairs:
                texts.append(pair[1])

            results = self.analyzer.analyze(texts)
            sentiments = []

            for i in range(len(pairs)):
                doc_id = pairs[i][0]
                result = results[i]
                sentiments.append({
                    "document_id": doc_id,
                    "model_name": model_name,
                    "label": result["label"],
                    "confidence": result["confidence"],
                    "probs": result["probs"]
                })

            saved = self.sentiment_repo.add_many(sentiments)
            if saved == 0:
                break

            scored += saved

        return scored

    def run(self, keyword: str, keyword_id: int, since: datetime) -> dict:
        run_id = self.run_repo.start_run(keyword_id)
        fetched = 0
        inserted = 0

        try:
            fetched, documents = self.collect(keyword, keyword_id, since)
            inserted = self.document_repo.add_many(documents)
            scored = self.score()
        except Exception as e:
            self.run_repo.finish_run(run_id, fetched, inserted, error=str(e))
            raise

        self.run_repo.finish_run(run_id, fetched, inserted)
        return {"fetched": fetched, "inserted": inserted, "scored": scored}