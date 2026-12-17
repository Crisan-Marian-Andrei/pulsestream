from sqlalchemy import func, select

from app.db.models import Sentiment
from app.db.repositories import (
    DocumentRepository,
    KeywordRepository,
    PipelineRunRepository,
    SentimentRepository,
    StatsRepository,
)
from tests.helpers import make_item

LABELS = ("positive", "neutral", "negative")


class FakeAnalyzer:
    # same interface as SentimentAnalyzer, without transformers
    def __init__(self, model_name="fake-model"):
        self.model_name = model_name

    def analyze(self, texts: list[str]) -> list[dict]:
        results = []
        for text in texts:
            lowered = text.lower()
            if "good" in lowered:
                label = "positive"
            elif "bad" in lowered:
                label = "negative"
            else:
                label = "neutral"
            probs = {name: 0.05 for name in LABELS}
            probs[label] = 0.9
            results.append({"label": label, "confidence": probs[label], "probs": probs})
        return results


# content -> expected label; dict order is the insertion order
EXPECTED = {
    "Tesla had a good quarter": "positive",
    "Another good day for Tesla stock": "positive",
    "Bad news about the Tesla recall": "negative",
    "Tesla opens a new factory": "neutral",
}


def run_ingestion(session):
    keyword = KeywordRepository(session).get_or_create("tesla")
    runs = PipelineRunRepository(session)
    run_id = runs.start_run(keyword.id)

    items = [make_item(keyword.id, str(i), content) for i, content in enumerate(EXPECTED)]
    # same external_id as the first item, different content
    items.append(make_item(keyword.id, "0", "Tesla had a good quarter, updated"))

    inserted = DocumentRepository(session).add_many(items)
    runs.finish_run(run_id, fetched=len(items), inserted=inserted)
    return run_id, inserted


def run_analysis(session, analyzer):
    rows = DocumentRepository(session).get_unscored(analyzer.model_name, limit=100)
    results = analyzer.analyze([content for _id, content in rows])
    sentiments = []
    for (document_id, _content), result in zip(rows, results):
        sentiments.append({
            "document_id": document_id,
            "model_name": analyzer.model_name,
            "label": result["label"],
            "confidence": result["confidence"],
            "probs": result["probs"],
        })
    return rows, SentimentRepository(session).add_many(sentiments)


def test_full_flow(session):
    analyzer = FakeAnalyzer("fake-model")
    run_id, inserted = run_ingestion(session)

    assert inserted == 4
    run = next(r for r in PipelineRunRepository(session).list_recent() if r["id"] == run_id)
    assert run["fetched"] == 5
    assert run["inserted"] == 4
    assert run["status"] == "success"
    assert run["term"] == "tesla"

    rows, added = run_analysis(session, analyzer)
    assert len(rows) == 4
    assert added == 4
    assert DocumentRepository(session).get_unscored(analyzer.model_name) == []

    # check by content, so a misalignment between texts and results is caught
    mentions = DocumentRepository(session).list_mentions(analyzer.model_name, limit=100)
    assert len(mentions) == 4
    assert {m["content"]: m["label"] for m in mentions} == EXPECTED
    assert all(m["model"] == analyzer.model_name for m in mentions)

    # second pass: nothing left to score
    rows, added = run_analysis(session, analyzer)
    assert rows == []
    assert added == 0

    distribution = StatsRepository(session).distribution(analyzer.model_name)
    assert distribution["total"] == 4
    assert distribution["counts"] == {"positive": 2, "neutral": 1, "negative": 1}


def test_second_model_scores_same_documents(session):
    first = FakeAnalyzer("fake-model")
    second = FakeAnalyzer("fake-model-2")
    run_ingestion(session)
    run_analysis(session, first)

    assert len(DocumentRepository(session).get_unscored(second.model_name)) == 4
    rows, added = run_analysis(session, second)
    assert len(rows) == 4
    assert added == 4

    per_model = dict(session.execute(
        select(Sentiment.model_name, func.count(Sentiment.id)).group_by(Sentiment.model_name)
    ).all())
    assert per_model == {"fake-model": 4, "fake-model-2": 4}

    stats = StatsRepository(session)
    for analyzer in (first, second):
        assert stats.distribution(analyzer.model_name)["total"] == 4
        assert DocumentRepository(session).get_unscored(analyzer.model_name) == []


def test_failed_run_is_logged(session):
    keyword = KeywordRepository(session).get_or_create("tesla")
    runs = PipelineRunRepository(session)
    run_id = runs.start_run(keyword.id)
    runs.finish_run(run_id, fetched=0, inserted=0, error="timeout")

    run = next(r for r in runs.list_recent() if r["id"] == run_id)
    assert run["status"] == "failed"
    assert run["error"] == "timeout"
    assert run["fetched"] == 0
    assert run["inserted"] == 0
