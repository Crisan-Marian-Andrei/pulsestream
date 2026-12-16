from datetime import datetime

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.db.models import Base, Document, PipelineRun, Sentiment, Keyword
from app.db.repositories import (
    DocumentRepository,
    KeywordRepository,
    PipelineRunRepository,
    SentimentRepository,
    StatsRepository,
)

from app.db.session import engine

@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s
        
def test_add_keyword(session):
    repo = KeywordRepository(session)
    keyword = repo.add("test", 2)
    assert keyword.id is not None
    assert keyword.term == "test"
    assert keyword.interval_minutes == 2
    assert len(repo.list_all()) == 1

def test_get_or_create_existing(session):
    repo = KeywordRepository(session)
    first = repo.get_or_create("tesla")
    second = repo.get_or_create("tesla")
    assert first.id == second.id
    assert len(repo.list_all()) == 1

def test_get_or_create_new_default_interval(session):
    repo = KeywordRepository(session)
    keyword = repo.get_or_create("nvidia")
    assert keyword.id is not None
    assert keyword.interval_minutes == 30
    assert len(repo.list_all()) == 1

def make_item(keyword_id, external_id, content,
              published_at=datetime(2026, 1, 1), source="reddit"):
    return {
        "keyword_id": keyword_id,
        "source": source,
        "external_id": external_id,
        "content": content,
        "url": "http://example.com",
        "published_at": published_at,
    }

def test_add_many_skips_duplicates(session):
    keyword = KeywordRepository(session).add("test", 2)
    repo = DocumentRepository(session)
    items = [
        make_item(keyword.id, "1", "text a"),
        make_item(keyword.id, "2", "text b"),
        make_item(keyword.id, "2", "text c")
    ]
    assert repo.add_many(items) == 2
    assert len(session.scalars(select(Document)).all()) == 2
    
def test_add_many_skips_same_content(session):
    keyword = KeywordRepository(session).add("test", 2)
    repo = DocumentRepository(session)
    items = [
        make_item(keyword.id, "1", "text a"),
        make_item(keyword.id, "2", "text a"),
    ]
    assert repo.add_many(items) == 1
    assert len(session.scalars(select(Document)).all()) == 1


def test_same_text_under_two_keywords(session):
    kw_repo = KeywordRepository(session)
    kw1 = kw_repo.add("tesla", 30)
    kw2 = kw_repo.add("nvidia", 30)
    repo = DocumentRepository(session)
    assert repo.add_many([make_item(kw1.id, "1", "same text")]) == 1
    assert repo.add_many([make_item(kw2.id, "1", "same text")]) == 1
    assert repo.add_many([make_item(kw1.id, "9", "same text")]) == 0
    assert len(session.scalars(select(Document)).all()) == 2

def test_add_many_long_external_id(session):
    keyword = KeywordRepository(session).add("test", 2)
    repo = DocumentRepository(session)
    long_id = "x" * 372
    item = make_item(keyword.id, long_id, "text a")
    item["published_at"] = datetime(2026, 3, 15, 12, 30)
    assert item["published_at"].tzinfo is None
    assert repo.add_many([item]) == 1
    docs = session.scalars(select(Document)).all()
    assert len(docs) == 1
    assert docs[0].external_id == long_id
    assert len(docs[0].external_id) == 372


def test_sentiment_add_many(session):
    keyword = KeywordRepository(session).add("test", 2)
    DocumentRepository(session).add_many([make_item(keyword.id, "1", "text a")])
    doc = session.scalars(select(Document)).first()
    repo = SentimentRepository(session)

    result = {
        "document_id": doc.id,
        "model_name": "m1",
        "label": "positive",
        "confidence": 0.9,
        "probs": {"positive": 0.9, "neutral": 0.07, "negative": 0.03},
    }
    assert repo.add_many([result]) == 1
    assert repo.add_many([result]) == 0
    assert len(session.scalars(select(Sentiment)).all()) == 1

def test_get_unscored(session):
    keyword = KeywordRepository(session).add("test", 2)
    repo = DocumentRepository(session)
    repo.add_many([make_item(keyword.id, "1", "text a"), make_item(keyword.id, "2", "text b")])
    docs = session.scalars(select(Document)).all()
    doc1 = docs[0]
    doc2 = docs[1]
    sentiment = {
        "document_id": doc1.id,
        "model_name": "m1",
        "label": "positive",
        "confidence": 0.9,
        "probs": {"positive": 0.9, "neutral": 0.07, "negative": 0.03},
    }
    SentimentRepository(session).add_many([sentiment])

    result = repo.get_unscored("m1")
    assert len(result) == 1
    assert result[0][0] == doc2.id
    assert result[0][1] == "text b"

    result = repo.get_unscored("m2")
    assert len(result) == 2

    result = repo.get_unscored("m2", limit=1)
    assert len(result) == 1


def test_pipeline_run_in_progress(session):
    keyword = KeywordRepository(session).add("test", 2)
    repo = PipelineRunRepository(session)
    run_id = repo.start_run(keyword.id)
    run = session.get(PipelineRun, run_id)
    assert run.started_at is not None
    assert run.finished_at is None


def test_pipeline_run_success(session):
    keyword = KeywordRepository(session).add("test", 2)
    repo = PipelineRunRepository(session)
    run_id = repo.start_run(keyword.id)
    repo.finish_run(run_id, 10, 7)
    run = session.get(PipelineRun, run_id)
    assert run.finished_at is not None
    assert run.fetched == 10
    assert run.inserted == 7
    assert run.error is None


def test_pipeline_run_failed(session):
    keyword = KeywordRepository(session).add("test", 2)
    repo = PipelineRunRepository(session)
    run_id = repo.start_run(keyword.id)
    repo.finish_run(run_id, 0, 0, error="timeout")
    run = session.get(PipelineRun, run_id)
    assert run.finished_at is not None
    assert run.error == "timeout"


def make_doc(keyword_id, external_id, content, published_at):
    item = make_item(keyword_id, external_id, content)
    item["published_at"] = published_at
    return item


def make_sentiment(document_id, model_name, label, confidence, positive, neutral, negative):
    return {
        "document_id": document_id,
        "model_name": model_name,
        "label": label,
        "confidence": confidence,
        "probs": {"positive": positive, "neutral": neutral, "negative": negative},
    }


def stats_data(session):
    kw1 = KeywordRepository(session).add("kw1", 2)
    kw2 = KeywordRepository(session).add("kw2", 2)
    DocumentRepository(session).add_many([
        make_doc(kw1.id, "1", "doc 1", datetime(2026, 1, 1, 10, 0)),
        make_doc(kw1.id, "2", "doc 2", datetime(2026, 1, 1, 18, 0)),
        make_doc(kw1.id, "3", "doc 3", datetime(2026, 1, 2, 9, 0)),
        make_doc(kw1.id, "4", "doc 4", datetime(2026, 1, 2, 12, 0)),
        make_doc(kw2.id, "5", "doc 5", datetime(2026, 1, 1, 11, 0)),
    ])
    d1, d2, d3, d4, d5 = session.scalars(select(Document).order_by(Document.id)).all()
    SentimentRepository(session).add_many([
        make_sentiment(d1.id, "m1", "positive", 0.8, 0.8, 0.1, 0.1),
        make_sentiment(d2.id, "m1", "negative", 0.7, 0.1, 0.2, 0.7),
        make_sentiment(d3.id, "m1", "positive", 0.9, 0.9, 0.05, 0.05),
        make_sentiment(d4.id, "m1", "neutral", 0.6, 0.2, 0.6, 0.2),
        # noise: other model / other keyword, must be ignored
        make_sentiment(d1.id, "m2", "negative", 0.99, 0.0, 0.01, 0.99),
        make_sentiment(d5.id, "m1", "positive", 0.95, 0.95, 0.05, 0.0),
    ])
    return kw1, d1, d3


def test_daily_sentiment(session):
    kw1, d1, d3 = stats_data(session)
    result = StatsRepository(session).daily_sentiment(kw1.id, "m1")
    # (0.7 - 0.6) / 2 and (0.85 + 0.0) / 2
    assert len(result) == 2
    assert str(result[0].day) == "2026-01-01"
    assert result[0].score == pytest.approx(0.05)
    assert str(result[1].day) == "2026-01-02"
    assert result[1].score == pytest.approx(0.425)


def test_label_distribution(session):
    kw1, d1, d3 = stats_data(session)
    result = StatsRepository(session).label_distribution(kw1.id, "m1")
    assert [(r.label, r.count) for r in result] == [
        ("negative", 1),
        ("neutral", 1),
        ("positive", 2),
    ]


def test_top_mentions(session):
    kw1, d1, d3 = stats_data(session)
    result = StatsRepository(session).top_mentions(kw1.id, "m1", limit=2)
    assert [r.id for r in result] == [d3.id, d1.id]
    assert result[0].confidence == pytest.approx(0.9)
    assert result[1].confidence == pytest.approx(0.8)
    
def test_delete_keyword_cascades(session):
    kw_repo = KeywordRepository(session)
    kw1 = kw_repo.add("tesla", 30)
    kw2 = kw_repo.add("nvidia", 30)
    
    DocumentRepository(session).add_many([
        make_item(kw1.id, "1", "aaaaa"),
        make_item(kw2.id, "2", "bbbb")
    ])
    
    doc1 = session.scalars(select(Document).where(Document.keyword_id == kw1.id)).first()
    SentimentRepository(session).add_many([{
        "document_id": doc1.id,
        "model_name": "m1",
        "label": "positive",
        "confidence": 0.9,
        "probs": {"positive": 0.9, "neutral": 0.07, "negative": 0.03},
    }])
    PipelineRunRepository(session).start_run(kw1.id)
    
    assert kw_repo.delete(kw1.id)
    
    assert len(session.scalars(select(Keyword)).all()) == 1
    assert len(session.scalars(select(Document)).all()) == 1
    assert len(session.scalars(select(Sentiment)).all()) == 0
    assert len(session.scalars(select(PipelineRun)).all()) == 0
    
def test_delete_and_update_missing_keyword(session):
    repo = KeywordRepository(session)
    assert repo.delete(9999) is False
    assert repo.update_interval(9999, 10) is False

def test_update_interval(session):
    repo = KeywordRepository(session)
    kw = repo.add("tesla", 30)
    repo.update_interval(kw.id, 10)
    session.rollback()
    assert session.get(Keyword, kw.id).interval_minutes == 10
    
def test_foreign_keys_enabled():
    with engine.connect() as conn:
        assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1
        
def test_list_recent_runs(session):
    kw_repo = KeywordRepository(session)
    kw1 = kw_repo.add("tesla", 30)
    kw2 = kw_repo.add("nvidia", 30)
    repo = PipelineRunRepository(session)

    run1 = repo.start_run(kw1.id)
    repo.finish_run(run1, fetched=10, inserted=4)             # success
    run2 = repo.start_run(kw1.id)
    repo.finish_run(run2, fetched=0, inserted=0, error="timeout")  # failed
    repo.start_run(kw1.id)                                    # running
    repo.start_run(kw2.id)                                    # alt keyword

    rows = repo.list_recent(term="tesla")
    assert [r["status"] for r in rows] == ["running", "failed", "success"]
    assert all(r["term"] == "tesla" for r in rows)
    assert len(repo.list_recent(limit=2)) == 2


def make_scored(session, keyword_id, ext, content, day, label, model="m1"):
    DocumentRepository(session).add_many(
        [make_item(keyword_id, ext, content, published_at=datetime(2026, 1, day))]
    )
    doc = session.scalars(select(Document).where(Document.external_id == ext)).one()
    probs = {"positive": 0.1, "neutral": 0.1, "negative": 0.1}
    probs[label] = 0.8
    SentimentRepository(session).add_many([{
        "document_id": doc.id, "model_name": model, "label": label,
        "confidence": 0.8, "probs": probs,
    }])


def test_list_mentions(session):
    kw_repo = KeywordRepository(session)
    kw1 = kw_repo.add("tesla", 30)
    kw2 = kw_repo.add("nvidia", 30)
    make_scored(session, kw1.id, "1", "a", 1, "positive")
    make_scored(session, kw1.id, "2", "b", 2, "negative")
    make_scored(session, kw1.id, "3", "c", 3, "positive")
    make_scored(session, kw2.id, "4", "d", 4, "positive")            
    make_scored(session, kw1.id, "5", "e", 5, "positive", model="m2") 

    repo = DocumentRepository(session)

    rows = repo.list_mentions("m1", term="tesla")
    assert [r["content"] for r in rows] == ["c", "b", "a"]  
    assert repo.count_mentions("m1", term="tesla") == 3

    rows = repo.list_mentions("m1", term="tesla", label="positive")
    assert [r["content"] for r in rows] == ["c", "a"]

    rows = repo.list_mentions("m1", term="tesla", limit=2, offset=1)
    assert [r["content"] for r in rows] == ["b", "a"]
    assert repo.count_mentions("m1", term="tesla") == 3        
    rows = repo.list_mentions("m1", term="tesla", date_from=datetime(2026, 1, 2))
    assert [r["content"] for r in rows] == ["c", "b"]
