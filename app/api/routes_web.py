import threading
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, redirect, render_template, request, url_for

from app.api.components.kpi_card import MentionsKPICard, SentimentKPICard
from app.api.components.mention import Mention
from app.api.components.run_info import RunInfo
from app.api.components.sentiment_info import SentimentInfo
from app.api.db import get_db
from app.cli import run_once
from app.db.models import Keyword
from app.db.repositories import (
    DocumentRepository,
    KeywordRepository,
    PipelineRunRepository,
    StatsRepository,
)
from app.ingestion.registry import SOURCES
from app.nlp.analyzer import analyzer

web_bp = Blueprint("web", __name__)

SOURCE_LABELS = {
    "google_news": "RSS",
    "hackernews": "Hacker News",
}


def _format_source(source: str) -> str:
    return SOURCE_LABELS.get(source, source)


def _source_options() -> list[tuple[str, str]]:
    return [(name, _format_source(name)) for name in SOURCES]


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


def _parse_date_range() -> tuple[datetime | None, datetime | None]:
    raw_days = request.args.get("days")
    if raw_days:
        try:
            days = int(raw_days)
            if days > 0:
                since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)
                return since, None
        except ValueError:
            pass

    date_from = None
    date_to = None

    raw_from = request.args.get("date_from")
    if raw_from:
        try:
            date_from = datetime.fromisoformat(raw_from)
        except ValueError:
            date_from = None

    raw_to = request.args.get("date_to")
    if raw_to:
        try:
            date_to = datetime.fromisoformat(raw_to) + timedelta(days=1)
        except ValueError:
            date_to = None

    return date_from, date_to


def _get_overview_data(
    db,
    model_name: str,
    term: str | None = None,
    source: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> dict:
    dist = StatsRepository(db).distribution(
        model_name, term=term, source=source, date_from=date_from, date_to=date_to
    )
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
        model_name,
        term=term,
        source=source,
        date_from=date_from,
        date_to=date_to,
        limit=5,
        order="confidence",
    )
    top_mentions = [_to_mention(item) for item in raw_top_mentions]

    timeline = StatsRepository(db).timeline(
        model_name, term=term, source=source, date_from=date_from, date_to=date_to
    )

    return {
        "mentions_card": mentions_card,
        "sentiment_cards": sentiment_cards,
        "top_mentions": top_mentions,
        "charts_data": {
            "timeline": timeline,
            "distribution": counts,
        },
    }


def _get_mentions_data(
    db,
    model_name: str,
    term: str | None = None,
    source: str | None = None,
    label: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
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
        date_from=date_from,
        date_to=date_to,
        limit=per_page,
        offset=offset,
    )
    mentions_list = [_to_mention(item) for item in raw_mentions]
    total_mentions = doc_repo.count_mentions(
        model_name,
        term=term,
        label=label,
        source=source,
        date_from=date_from,
        date_to=date_to,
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


@web_bp.get("/")
def redirect_overview():
    return redirect(url_for("web.overview"))


@web_bp.get("/overview")
def overview():
    db = get_db()
    model_name = current_app.config["SENTIMENT_MODEL"]
    keywords = [kw.term for kw in KeywordRepository(db).list_all()]
    data = _get_overview_data(db, model_name)

    return render_template(
        "overview.html",
        keywords=keywords,
        sources=_source_options(),
        **data,
    )


@web_bp.get("/overview/content")
def overview_partial():
    model_name = current_app.config["SENTIMENT_MODEL"]
    term = request.args.get("keyword") or None
    source = request.args.get("source") or None
    date_from, date_to = _parse_date_range()
    data = _get_overview_data(
        get_db(),
        model_name,
        term=term,
        source=source,
        date_from=date_from,
        date_to=date_to,
    )

    return render_template("partials/overview_content.html", **data)


@web_bp.get("/mentions")
def mentions():
    db = get_db()
    model_name = current_app.config["SENTIMENT_MODEL"]
    keywords = [kw.term for kw in KeywordRepository(db).list_all()]
    data = _get_mentions_data(db, model_name)

    return render_template(
        "mentions.html",
        keywords=keywords,
        sources=_source_options(),
        **data,
    )


@web_bp.get("/mentions/content")
def mentions_partial():
    model_name = current_app.config["SENTIMENT_MODEL"]
    term = request.args.get("keyword") or None
    source = request.args.get("source") or None
    label = request.args.get("label") or None
    date_from, date_to = _parse_date_range()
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
        date_from=date_from,
        date_to=date_to,
        page=page,
    )
    return render_template("partials/mentions_content.html", **data)


@web_bp.get("/keywords")
def keywords():
    db = get_db()
    active_keywords = KeywordRepository(db).list_all()
    recent_runs = _get_recent_runs(db)

    return render_template(
        "keywords.html",
        active_keywords=active_keywords,
        recent_runs=recent_runs,
    )


@web_bp.post("/keywords")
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


@web_bp.delete("/keywords/<int:keyword_id>")
def delete_keyword(keyword_id: int):
    deleted = KeywordRepository(get_db()).delete(keyword_id)
    if not deleted:
        return ("", 404)
    return ("", 200, {"HX-Trigger": "refreshRuns"})


@web_bp.post("/keywords/<int:keyword_id>/run")
def run_keyword(keyword_id: int):
    db = get_db()
    kw = db.get(Keyword, keyword_id)
    if kw is None:
        return ("", 404)

    runner = current_app.config.get("RUN_PIPELINE_FN", run_once)
    thread = threading.Thread(
        target=runner,
        args=(kw.term, 7, analyzer),
        daemon=True,
    )
    thread.start()

    return render_template(
        "partials/recent_runs_list.html",
        recent_runs=_get_recent_runs(db),
        force_poll=True,
    )


@web_bp.get("/keywords/runs")
def recent_runs_partial():
    return render_template(
        "partials/recent_runs_list.html",
        recent_runs=_get_recent_runs(get_db()),
        force_poll=False,
    )
