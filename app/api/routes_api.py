import threading
from datetime import datetime

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import select

from app.api.db import get_db
from app.cli import run_once
from app.db.models import Keyword
from app.db.repositories import (
    DocumentRepository,
    KeywordRepository,
    PipelineRunRepository,
    StatsRepository,
)
from app.nlp.analyzer import analyzer

api_bp = Blueprint("api", __name__, url_prefix="/api")


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value)


def _serialize_dt(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt is not None else None


def _serialize_keyword(kw: Keyword) -> dict:
    return {
        "id": kw.id,
        "term": kw.term,
        "interval_minutes": kw.interval_minutes,
        "created_at": _serialize_dt(kw.created_at),
    }


@api_bp.get("/keywords")
def list_keywords():
    keywords = KeywordRepository(get_db()).list_all()
    return jsonify([_serialize_keyword(kw) for kw in keywords])


@api_bp.post("/keywords")
def create_keyword():
    payload = request.get_json(silent=True) or {}
    term = str(payload.get("term", "")).strip().lower()
    if not term:
        return jsonify({"error": "Field 'term' is required"}), 400

    try:
        interval = int(payload.get("interval_minutes", 30))
        if interval < 1:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "Field 'interval_minutes' must be a positive integer"}), 400

    kw = KeywordRepository(get_db()).get_or_create(term, interval)
    return jsonify(_serialize_keyword(kw)), 201


@api_bp.delete("/keywords/<int:keyword_id>")
def delete_keyword(keyword_id: int):
    deleted = KeywordRepository(get_db()).delete(keyword_id)
    if not deleted:
        return jsonify({"error": "Keyword not found"}), 404
    return jsonify({"deleted": True}), 200


@api_bp.get("/stats/timeline")
def stats_timeline():
    model_name = current_app.config["SENTIMENT_MODEL"]
    term = request.args.get("keyword") or None
    source = request.args.get("source") or None
    try:
        date_from = _parse_date(request.args.get("date_from"))
        date_to = _parse_date(request.args.get("date_to"))
    except ValueError:
        return jsonify({"error": "Invalid date format (expected ISO format)"}), 400

    data = StatsRepository(get_db()).timeline(
        model_name,
        term=term,
        source=source,
        date_from=date_from,
        date_to=date_to,
    )
    return jsonify(data)


@api_bp.get("/stats/distribution")
def stats_distribution():
    model_name = current_app.config["SENTIMENT_MODEL"]
    term = request.args.get("keyword") or None
    source = request.args.get("source") or None
    try:
        date_from = _parse_date(request.args.get("date_from"))
        date_to = _parse_date(request.args.get("date_to"))
    except ValueError:
        return jsonify({"error": "Invalid date format (expected ISO format)"}), 400

    data = StatsRepository(get_db()).distribution(
        model_name,
        term=term,
        source=source,
        date_from=date_from,
        date_to=date_to,
    )
    return jsonify(data)


@api_bp.get("/mentions")
def list_mentions():
    model_name = current_app.config["SENTIMENT_MODEL"]
    term = request.args.get("keyword") or None
    label = request.args.get("label") or None
    source = request.args.get("source") or None
    order = request.args.get("order", "recent")
    if order not in ("recent", "confidence"):
        return jsonify({"error": "Field 'order' must be 'recent' or 'confidence'"}), 400

    try:
        date_from = _parse_date(request.args.get("date_from"))
        date_to = _parse_date(request.args.get("date_to"))
        page = max(1, int(request.args.get("page", 1)))
        limit = min(100, max(1, int(request.args.get("limit", 20))))
    except ValueError:
        return jsonify({"error": "Invalid query parameter"}), 400

    offset = (page - 1) * limit
    doc_repo = DocumentRepository(get_db())
    items = doc_repo.list_mentions(
        model_name,
        term=term,
        label=label,
        source=source,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
        order=order,
    )
    for item in items:
        item["published_at"] = _serialize_dt(item["published_at"])

    total = doc_repo.count_mentions(
        model_name,
        term=term,
        label=label,
        source=source,
        date_from=date_from,
        date_to=date_to,
    )
    return jsonify({"total": total, "page": page, "limit": limit, "items": items})


@api_bp.get("/runs")
def list_runs():
    term = request.args.get("keyword") or None
    try:
        limit = min(100, max(1, int(request.args.get("limit", 20))))
    except ValueError:
        return jsonify({"error": "Invalid 'limit' parameter"}), 400

    runs = PipelineRunRepository(get_db()).list_recent(limit=limit, term=term)
    for run in runs:
        run["started_at"] = _serialize_dt(run["started_at"])
        run["finished_at"] = _serialize_dt(run["finished_at"])

    return jsonify(runs)


@api_bp.post("/runs")
def trigger_run():
    payload = request.get_json(silent=True) or {}
    db = get_db()

    kw = None
    if "keyword_id" in payload:
        try:
            kw = db.get(Keyword, int(payload["keyword_id"]))
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid 'keyword_id'"}), 400
    elif "keyword" in payload:
        term = str(payload["keyword"]).strip().lower()
        if term:
            kw = db.scalars(select(Keyword).where(Keyword.term == term)).first()
    else:
        return jsonify({"error": "Provide 'keyword' or 'keyword_id'"}), 400

    if kw is None:
        return jsonify({"error": "Keyword not found"}), 404

    try:
        days = max(1, int(payload.get("days", 7)))
    except (TypeError, ValueError):
        return jsonify({"error": "Field 'days' must be a positive integer"}), 400

    runner = current_app.config.get("RUN_PIPELINE_FN", run_once)
    thread = threading.Thread(
        target=runner,
        args=(kw.term, days, analyzer),
        daemon=True,
    )
    thread.start()

    return jsonify({"status": "started", "keyword": kw.term}), 202
