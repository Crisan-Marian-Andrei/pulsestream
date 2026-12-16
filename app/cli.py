import argparse
from datetime import datetime, timedelta, timezone

from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.schedulers.blocking import BlockingScheduler

from app.db.repositories import (
    DocumentRepository,
    KeywordRepository,
    PipelineRunRepository,
    SentimentRepository,
)
from app.db.session import SessionLocal, init_db
from app.ingestion.registry import get_sources
from app.nlp.analyzer import SentimentAnalyzer
from app.pipeline import Pipeline


def run_once(keyword: str, days: int, analyzer=None):
    if analyzer is None:
        analyzer = SentimentAnalyzer()

    init_db()
    session = SessionLocal()

    try:
        kw = KeywordRepository(session).get_or_create(keyword.lower())
        pipeline = Pipeline(
            get_sources(["google_news", "hackernews"]),
            analyzer,
            DocumentRepository(session),
            SentimentRepository(session),
            PipelineRunRepository(session),
        )

        since = datetime.now(timezone.utc) - timedelta(days=days)
        summary = pipeline.run(kw.term, kw.id, since)
        print(summary)
    finally:
        session.close()


def run_worker():
    init_db()
    session = SessionLocal()
    keywords = KeywordRepository(session).list_all()
    jobs = []
    for kw in keywords:
        jobs.append((kw.term, kw.interval_minutes))
    session.close()

    if not jobs:
        print("No keywords. Add one with: python -m app.cli run --keyword tesla")
        return

    analyzer = SentimentAnalyzer()
    scheduler = BlockingScheduler(
    timezone="UTC",
    executors={"default": ThreadPoolExecutor(max_workers=1)},
)
    for term, interval in jobs:
        scheduler.add_job(
            run_once,
            "interval",
            minutes=interval,
            args=[term, 1, analyzer],
            next_run_time=datetime.now(timezone.utc),
            max_instances=1,
            misfire_grace_time=None,
            coalesce=True,
        )
        print(f"Scheduled {term} to run every {interval} minutes")

    try:
        scheduler.start()
    except KeyboardInterrupt:
        print("Worker stopped")


def main():
    parser = argparse.ArgumentParser(description="PulseStream pipeline")
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run")
    subparsers.add_parser("worker")
    run_parser.add_argument("--keyword", required=True)
    run_parser.add_argument("--days", type=int, default=1)
    args = parser.parse_args()
    if args.command == "run":
        run_once(args.keyword, args.days)
    elif args.command == "worker":
        run_worker()


if __name__ == "__main__":
    main()