from datetime import datetime, timedelta, timezone

import requests

from app.ingestion.base import RawItem
from app.pipeline import Pipeline, to_document


class FakeSource:
    def __init__(self, items):
        self.items = items

    def fetch(self, keyword, since):
        return self.items


class FakeAnalyzer:
    model_name = "fake-model"

    def analyze(self, texts):
        results = []
        for text in texts:
            results.append({
                "label": "neutral",
                "confidence": 1.0,
                "probs": {"positive": 0.0, "neutral": 1.0, "negative": 0.0},
            })
        return results


class FakeSentimentRepo:
    def __init__(self):
        self.saved = []

    def add_many(self, sentiments):
        for sentiment in sentiments:
            self.saved.append(sentiment)
        return len(sentiments)


class FakeDocumentRepo:
    def __init__(self, sentiment_repo):
        self.docs = []
        self.sentiment_repo = sentiment_repo

    def add_many(self, documents):
        for doc in documents:
            new_doc = dict(doc)
            new_doc["id"] = len(self.docs) + 1
            self.docs.append(new_doc)
        return len(documents)

    def get_unscored(self, model_name, limit):
        scored_ids = []
        for sentiment in self.sentiment_repo.saved:
            scored_ids.append(sentiment["document_id"])

        pairs = []
        for doc in self.docs:
            if doc["id"] not in scored_ids:
                pairs.append((doc["id"], doc["content"]))

        return pairs[:limit]


class FakeRunRepo:
    def __init__(self):
        self.finished = None

    def start_run(self, keyword_id):
        return 1

    def finish_run(self, run_id, fetched, inserted, error=None):
        self.finished = {"fetched": fetched, "inserted": inserted, "error": error}


class DownSource:
    name = "down"

    def fetch(self, keyword, since):
        raise requests.exceptions.ConnectionError("no network")


def make_item(external_id, title, body=""):
    return RawItem(source="test", external_id=external_id, url="http://x",
                   title=title, body=body, published_at=datetime.now(timezone.utc))


def test_collect_filters_irrelevant_items():
    item1 = make_item("1", "Tesla stock rises")
    item2 = make_item("2", "Apple releases new iPhone")
    source = FakeSource([item1, item2])
    pipeline = Pipeline([source], None, None, None, None)

    since = datetime.now(timezone.utc) - timedelta(days=1)
    fetched, documents = pipeline.collect("tesla", 1, since)

    assert fetched == 2
    assert len(documents) == 1
    assert documents[0]["external_id"] == "1"


def test_score_labels_all_documents():
    sentiment_repo = FakeSentimentRepo()
    document_repo = FakeDocumentRepo(sentiment_repo)
    pipeline = Pipeline([], FakeAnalyzer(), document_repo, sentiment_repo, None)

    document_repo.add_many([
        to_document(make_item("1", "Tesla one"), 1, "Tesla one"),
        to_document(make_item("2", "Tesla two"), 2, "Tesla two"),
        to_document(make_item("3", "Tesla three"), 3, "Tesla three"),
    ])

    scored = pipeline.score()

    assert scored == 3
    assert len(sentiment_repo.saved) == 3
    assert document_repo.get_unscored("fake-model", 100) == []


def test_run_records_counts():
    sentiment_repo = FakeSentimentRepo()
    document_repo = FakeDocumentRepo(sentiment_repo)
    run_repo = FakeRunRepo()
    source = FakeSource([
        make_item("1", "Tesla stock rises"),
        make_item("2", "Tesla opens new factory"),
    ])
    pipeline = Pipeline([source], FakeAnalyzer(), document_repo, sentiment_repo, run_repo)

    since = datetime.now(timezone.utc) - timedelta(days=1)
    summary = pipeline.run("tesla", 1, since)

    assert summary == {"fetched": 2, "inserted": 2, "scored": 2}
    assert run_repo.finished["error"] is None


def test_collect_skips_failing_source():
    good = FakeSource([make_item("1", "Tesla stock rises")])
    pipeline = Pipeline([DownSource(), good], None, None, None, None)

    since = datetime.now(timezone.utc) - timedelta(days=1)
    fetched, documents = pipeline.collect("tesla", 1, since)

    assert fetched == 1
    assert len(documents) == 1