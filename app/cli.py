import argparse
from datetime import datetime, timedelta, timezone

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


def run_once(keyword: str, days: int):
    init_db()
    session = SessionLocal()

    try:
        kw = KeywordRepository(session).get_or_create(keyword.lower())
        pipeline = Pipeline(
            get_sources(["google_news", "hackernews"]),
            SentimentAnalyzer(),
            DocumentRepository(session),
            SentimentRepository(session),
            PipelineRunRepository(session),
        )

        since = datetime.now(timezone.utc) - timedelta(days=days)
        summary = pipeline.run(kw.term, kw.id, since)
        print(summary)
    finally:
        session.close()


def main():
    parser = argparse.ArgumentParser(description="PulseStream pipeline")
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("--keyword", required=True)
    run_parser.add_argument("--days", type=int, default=1)
    args = parser.parse_args()
    if args.command == "run":
        run_once(args.keyword, args.days)


if __name__ == "__main__":
    main()