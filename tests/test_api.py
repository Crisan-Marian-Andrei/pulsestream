from datetime import datetime
import threading

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import create_app
from app.db.models import Base
from app.db.repositories import (
    DocumentRepository,
    KeywordRepository,
    PipelineRunRepository,
    SentimentRepository,
)

TEST_MODEL = "test-model"


@pytest.fixture
def test_env():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)

    triggered = []
    done_event = threading.Event()

    def fake_runner(term, days, analyzer):
        triggered.append((term, days))
        done_event.set()

    app = create_app(session_factory=session_factory)
    app.config["TESTING"] = True
    app.config["SENTIMENT_MODEL"] = TEST_MODEL
    app.config["RUN_PIPELINE_FN"] = fake_runner

    return {
        "app": app,
        "client": app.test_client(),
        "session_factory": session_factory,
        "triggered": triggered,
        "done_event": done_event,
    }


@pytest.fixture
def seeded_env(test_env):
    with test_env["session_factory"]() as session:
        kw_repo = KeywordRepository(session)
        doc_repo = DocumentRepository(session)
        sent_repo = SentimentRepository(session)
        run_repo = PipelineRunRepository(session)

        tesla = kw_repo.add("tesla", 30)
        openai = kw_repo.add("openai", 60)

        doc_repo.add_many(
            [
                {
                    "keyword_id": tesla.id,
                    "source": "hackernews",
                    "external_id": "hn-1",
                    "content": "Tesla Q4 deliveries beat expectations.",
                    "url": "https://news.ycombinator.com/item?id=1",
                    "title": "Tesla Q4 beat",
                    "author": "alice",
                    "published_at": datetime(2026, 12, 15, 10, 0),
                },
                {
                    "keyword_id": tesla.id,
                    "source": "google_news",
                    "external_id": "gn-1",
                    "content": "Tesla faces steering investigation.",
                    "url": "https://news.google.com/articles/1",
                    "title": "Tesla investigation",
                    "author": "Reuters",
                    "published_at": datetime(2026, 12, 16, 14, 0),
                },
                {
                    "keyword_id": openai.id,
                    "source": "google_news",
                    "external_id": "gn-2",
                    "content": "OpenAI releases model documentation update.",
                    "url": "https://news.google.com/articles/2",
                    "title": "OpenAI docs update",
                    "author": "TechNews",
                    "published_at": datetime(2026, 12, 16, 16, 0),
                },
            ]
        )

        sent_repo.add_many(
            [
                {
                    "document_id": 1,
                    "model_name": TEST_MODEL,
                    "label": "positive",
                    "confidence": 0.94,
                    "probs": {"positive": 0.94, "neutral": 0.04, "negative": 0.02},
                },
                {
                    "document_id": 2,
                    "model_name": TEST_MODEL,
                    "label": "negative",
                    "confidence": 0.88,
                    "probs": {"positive": 0.03, "neutral": 0.09, "negative": 0.88},
                },
                {
                    "document_id": 3,
                    "model_name": TEST_MODEL,
                    "label": "neutral",
                    "confidence": 0.80,
                    "probs": {"positive": 0.10, "neutral": 0.80, "negative": 0.10},
                },
            ]
        )

        run1 = run_repo.start_run(tesla.id)
        run_repo.finish_run(run1, fetched=20, inserted=2)

        run2 = run_repo.start_run(openai.id)
        run_repo.finish_run(run2, fetched=0, inserted=0, error="RSS timeout")

    return test_env


# --- REST API tests ---


def test_api_keywords_crud(test_env):
    client = test_env["client"]

    resp = client.get("/api/keywords")
    assert resp.status_code == 200
    assert resp.get_json() == []

    create = client.post("/api/keywords", json={"term": "Nvidia", "interval_minutes": 15})
    assert create.status_code == 201
    kw = create.get_json()
    assert kw["term"] == "nvidia"
    assert kw["interval_minutes"] == 15

    listed = client.get("/api/keywords").get_json()
    assert len(listed) == 1
    assert listed[0]["id"] == kw["id"]

    delete = client.delete(f"/api/keywords/{kw['id']}")
    assert delete.status_code == 200
    assert delete.get_json() == {"deleted": True}

    missing = client.delete(f"/api/keywords/{kw['id']}")
    assert missing.status_code == 404


def test_api_keywords_validation(test_env):
    client = test_env["client"]

    assert client.post("/api/keywords", json={}).status_code == 400
    assert client.post("/api/keywords", json={"term": "   "}).status_code == 400
    assert (
        client.post("/api/keywords", json={"term": "tesla", "interval_minutes": 0}).status_code
        == 400
    )


def test_api_stats_distribution(seeded_env):
    client = seeded_env["client"]

    all_dist = client.get("/api/stats/distribution")
    assert all_dist.status_code == 200
    assert all_dist.get_json() == {
        "total": 3,
        "counts": {"positive": 1, "neutral": 1, "negative": 1},
    }

    tesla_dist = client.get("/api/stats/distribution?keyword=tesla").get_json()
    assert tesla_dist == {
        "total": 2,
        "counts": {"positive": 1, "neutral": 0, "negative": 1},
    }

    hn_dist = client.get("/api/stats/distribution?source=hackernews").get_json()
    assert hn_dist["total"] == 1
    assert hn_dist["counts"]["positive"] == 1

    bad_date = client.get("/api/stats/distribution?date_from=not-a-date")
    assert bad_date.status_code == 400


def test_api_stats_timeline(seeded_env):
    client = seeded_env["client"]

    resp = client.get("/api/stats/timeline")
    assert resp.status_code == 200
    timeline = resp.get_json()
    assert len(timeline) == 2
    assert timeline[0]["date"] == "2026-12-15"
    assert timeline[0]["count"] == 1
    assert timeline[1]["date"] == "2026-12-16"
    assert timeline[1]["count"] == 2

    filtered = client.get("/api/stats/timeline?keyword=openai").get_json()
    assert len(filtered) == 1
    assert filtered[0]["date"] == "2026-12-16"


def test_api_mentions_filtering_and_pagination(seeded_env):
    client = seeded_env["client"]

    resp = client.get("/api/mentions?limit=2&page=1")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["total"] == 3
    assert body["page"] == 1
    assert len(body["items"]) == 2

    page2 = client.get("/api/mentions?limit=2&page=2").get_json()
    assert len(page2["items"]) == 1

    positive_only = client.get("/api/mentions?label=positive").get_json()
    assert positive_only["total"] == 1
    assert positive_only["items"][0]["title"] == "Tesla Q4 beat"

    by_conf = client.get("/api/mentions?order=confidence").get_json()
    assert by_conf["items"][0]["confidence"] == pytest.approx(0.94)

    assert client.get("/api/mentions?order=invalid").status_code == 400


def test_api_runs_list_and_trigger(seeded_env):
    client = seeded_env["client"]

    runs = client.get("/api/runs")
    assert runs.status_code == 200
    data = runs.get_json()
    assert len(data) == 2
    assert {r["status"] for r in data} == {"success", "failed"}

    tesla_runs = client.get("/api/runs?keyword=tesla").get_json()
    assert len(tesla_runs) == 1
    assert tesla_runs[0]["term"] == "tesla"

    trigger = client.post("/api/runs", json={"keyword": "tesla", "days": 3})
    assert trigger.status_code == 202
    assert trigger.get_json() == {"status": "started", "keyword": "tesla"}
    assert seeded_env["done_event"].wait(timeout=2.0)
    assert seeded_env["triggered"] == [("tesla", 3)]

    assert client.post("/api/runs", json={"keyword": "unknown"}).status_code == 404
    assert client.post("/api/runs", json={}).status_code == 400


# --- Web & HTMX routes tests ---


def test_web_root_redirects_to_overview(seeded_env):
    resp = seeded_env["client"].get("/")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/overview")


def test_web_overview_and_htmx_filter(seeded_env):
    client = seeded_env["client"]

    page = client.get("/overview")
    assert page.status_code == 200
    assert b"Sentiment Timeline" in page.data
    assert b"Tesla Q4 beat" in page.data

    filtered = client.get("/overview/content?keyword=openai")
    assert filtered.status_code == 200
    assert b"OpenAI docs update" in filtered.data
    assert b"Tesla Q4 beat" not in filtered.data

    date_filtered = client.get("/overview/content?date_from=2026-12-16&date_to=2026-12-16")
    assert date_filtered.status_code == 200
    assert b"Tesla Q4 beat" not in date_filtered.data
    assert b"Tesla investigation" in date_filtered.data


def test_web_mentions_and_htmx_pagination(seeded_env):
    client = seeded_env["client"]

    page = client.get("/mentions")
    assert page.status_code == 200
    assert b"Showing 1\xe2\x80\x933 of 3 mentions" in page.data

    filtered = client.get("/mentions/content?label=negative")
    assert filtered.status_code == 200
    assert b"Tesla investigation" in filtered.data
    assert b"Tesla Q4 beat" not in filtered.data


def test_web_keywords_htmx_actions(seeded_env):
    client = seeded_env["client"]

    page = client.get("/keywords")
    assert page.status_code == 200
    assert b"tesla" in page.data
    assert b"RSS timeout" in page.data

    added = client.post("/keywords", data={"keyword": "rust", "interval": "45"})
    assert added.status_code == 200
    assert b"rust" in added.data
    assert b"45 min" in added.data

    assert client.post("/keywords", data={"keyword": "   "}).status_code == 400

    run_resp = client.post("/keywords/1/run")
    assert run_resp.status_code == 200
    assert b"every 2s" in run_resp.data
    assert seeded_env["done_event"].wait(timeout=2.0)
    assert seeded_env["triggered"][0][0] == "tesla"

    runs_partial = client.get("/keywords/runs")
    assert runs_partial.status_code == 200

    deleted = client.delete("/keywords/1")
    assert deleted.status_code == 200
    assert deleted.headers.get("HX-Trigger") == "refreshRuns"
    assert client.delete("/keywords/999").status_code == 404
