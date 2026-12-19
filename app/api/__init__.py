# Flask Application Factory
import os
import threading

from flask import Flask, redirect, render_template, request, url_for

from app.api.components.kpi_card import MentionsKPICard, SentimentKPICard
from app.api.components.mention import Mention
from app.api.components.run_info import RunInfo
from app.api.components.sentiment_info import SentimentInfo
from app.api.db import close_db, get_db
from app.cli import run_once
from app.db.models import Keyword
from app.db.repositories import (
    DocumentRepository,
    KeywordRepository,
    PipelineRunRepository,
    StatsRepository,
)
from app.db.session import SessionLocal, init_db
from app.ingestion.registry import SOURCES
from app.nlp.analyzer import DEFAULT_MODEL, analyzer

SOURCE_LABELS = {
    "google_news": "RSS",
    "hackernews": "Hacker News",
}


def _format_source(source: str) -> str:
    return SOURCE_LABELS.get(source, source)


def _percentage(count: int, total: int) -> int:
    if total == 0:
        return 0
    return round(count / total * 100)


def _to_mention(item: dict) -> Mention:
    title = item["title"] or item["content"][:100]
    return Mention(
        title=title,
        description=item["content"],
        sentiment=SentimentInfo(item["label"], round(item["confidence"] * 100)),
        keyword=item["term"],
        source=_format_source(item["source"]),
        author=item["author"] or "-",
        date=item["published_at"],
        url=item["url"],
    )


def _get_recent_runs(db) -> list[RunInfo]:
    return [
        RunInfo(
            term=run["term"],
            status=run["status"],
            started_at=run["started_at"],
            finished_at=run["finished_at"],
            fetched=run["fetched"],
            inserted=run["inserted"],
            error=run["error"],
        )
        for run in PipelineRunRepository(db).list_recent()
    ]


def _get_overview_data(db, model_name: str, term: str | None = None, source: str | None = None) -> dict:
    dist = StatsRepository(db).distribution(model_name, term=term, source=source)
    total = dist["total"]
    counts = dist["counts"]

    mentions_card = MentionsKPICard.create(total)
    sentiment_cards = [
        SentimentKPICard.create(
            SentimentInfo("positive", _percentage(counts["positive"], total)),
            counts["positive"],
        ),
        SentimentKPICard.create(
            SentimentInfo("neutral", _percentage(counts["neutral"], total)),
            counts["neutral"],
        ),
        SentimentKPICard.create(
            SentimentInfo("negative", _percentage(counts["negative"], total)),
            counts["negative"],
        ),
    ]

    raw_top_mentions = DocumentRepository(db).list_mentions(
        model_name, term=term, source=source, limit=5, order="confidence"
    )
    top_mentions = [_to_mention(item) for item in raw_top_mentions]

    return {
        "mentions_card": mentions_card,
        "sentiment_cards": sentiment_cards,
        "top_mentions": top_mentions,
    }


def _get_mentions_data(
    db,
    model_name: str,
    term: str | None = None,
    source: str | None = None,
    label: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict:
    page = max(1, page)
    offset = (page - 1) * per_page

    doc_repo = DocumentRepository(db)
    raw_mentions = doc_repo.list_mentions(
        model_name,
        term=term,
        label=label,
        source=source,
        limit=per_page,
        offset=offset,
    )
    mentions_list = [_to_mention(item) for item in raw_mentions]
    total_mentions = doc_repo.count_mentions(
        model_name,
        term=term,
        label=label,
        source=source,
    )

    start_idx = offset + 1 if total_mentions > 0 and mentions_list else 0
    end_idx = offset + len(mentions_list)

    return {
        "mentions": mentions_list,
        "total_mentions": total_mentions,
        "page": page,
        "start_idx": start_idx,
        "end_idx": end_idx,
        "has_prev": page > 1,
        "has_next": offset + per_page < total_mentions,
    }


def create_app(session_factory=None) -> Flask:
    app = Flask(__name__)

    if session_factory is None:
        init_db()
        session_factory = SessionLocal

    app.config["SESSION_FACTORY"] = session_factory
    app.teardown_appcontext(close_db)

    model_name = os.environ.get("SENTIMENT_MODEL", DEFAULT_MODEL)
    sources = [(name, _format_source(name)) for name in SOURCES]

    # App routes
    @app.route("/")
    def redirect_overview():
        return redirect(url_for("overview"))

    @app.route("/overview")
    def overview():
        db = get_db()
        keywords = [kw.term for kw in KeywordRepository(db).list_all()]
        data = _get_overview_data(db, model_name)

        return render_template(
            "overview.html",
            keywords=keywords,
            sources=sources,
            **data,
        )

    @app.get("/overview/content")
    def overview_partial():
        term = request.args.get("keyword") or None
        source = request.args.get("source") or None
        data = _get_overview_data(get_db(), model_name, term=term, source=source)

        return render_template("partials/overview_content.html", **data)

    @app.route("/mentions")
    def mentions():
        db = get_db()
        keywords = [kw.term for kw in KeywordRepository(db).list_all()]
        data = _get_mentions_data(db, model_name)

        return render_template(
            "mentions.html",
            keywords=keywords,
            sources=sources,
            **data,
        )

    @app.get("/mentions/content")
    def mentions_partial():
        term = request.args.get("keyword") or None
        source = request.args.get("source") or None
        label = request.args.get("label") or None
        try:
            page = int(request.args.get("page", 1))
        except ValueError:
            page = 1

        data = _get_mentions_data(
            get_db(),
            model_name,
            term=term,
            source=source,
            label=label,
            page=page,
        )
        return render_template("partials/mentions_content.html", **data)

    @app.route("/keywords")
    def keywords():
        db = get_db()
        active_keywords = KeywordRepository(db).list_all()
        recent_runs = _get_recent_runs(db)

        return render_template(
            "keywords.html",
            active_keywords=active_keywords,
            recent_runs=recent_runs,
        )

    @app.post("/keywords")
    def add_keyword():
        term = request.form.get("keyword", "").strip().lower()
        if not term:
            return ("Keyword is required", 400)

        try:
            interval = int(request.form.get("interval", 30))
            if interval < 1:
                interval = 30
        except ValueError:
            interval = 30

        db = get_db()
        repo = KeywordRepository(db)
        repo.get_or_create(term, interval)
        return render_template(
            "partials/active_keywords_list.html",
            active_keywords=repo.list_all(),
        )

    @app.delete("/keywords/<int:keyword_id>")
    def delete_keyword(keyword_id: int):
        deleted = KeywordRepository(get_db()).delete(keyword_id)
        if not deleted:
            return ("", 404)
        return ("", 200, {"HX-Trigger": "refreshRuns"})

    @app.post("/keywords/<int:keyword_id>/run")
    def run_keyword(keyword_id: int):
        db = get_db()
        kw = db.get(Keyword, keyword_id)
        if kw is None:
            return ("", 404)

        thread = threading.Thread(
            target=run_once,
            args=(kw.term, 7, analyzer),
            daemon=True,
        )
        thread.start()

        return render_template(
            "partials/recent_runs_list.html",
            recent_runs=_get_recent_runs(db),
            force_poll=True,
        )

    @app.get("/keywords/runs")
    def recent_runs_partial():
        return render_template(
            "partials/recent_runs_list.html",
            recent_runs=_get_recent_runs(get_db()),
            force_poll=False,
        )

    return app
