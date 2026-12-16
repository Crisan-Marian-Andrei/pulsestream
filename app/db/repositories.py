import hashlib
import logging

from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import Document, Keyword, PipelineRun, Sentiment, utcnow

logger = logging.getLogger(__name__)


class KeywordRepository:
    def __init__(self, session: Session):
        self.session = session
        
    def add(self, term, interval_minutes) -> Keyword:
        keyword = Keyword(term=term, interval_minutes=interval_minutes)
        self.session.add(keyword)
        self.session.commit()
        return keyword

    def get_or_create(self, term: str, interval_minutes: int = 30) -> Keyword:
        keyword = self.session.scalars(select(Keyword).where(Keyword.term == term)).first()
        if keyword is None:
            keyword = self.add(term, interval_minutes)
        return keyword

    def list_all(self) -> list[Keyword]:
        return list(self.session.scalars(select(Keyword)).all())
    
    def delete(self, keyword_id: int) -> bool:
            keyword = self.session.get(Keyword, keyword_id) #find the row
            if keyword is None:
                return False
            self.session.delete(keyword)
            self.session.commit()
            return True
        
    def update_interval(self, keyword_id: int, interval_minutes: int) -> bool:
        keyword = self.session.get(Keyword, keyword_id)
        if keyword is None:
            return False
        keyword.interval_minutes = interval_minutes
        self.session.commit()
        return True
    
class DocumentRepository:
    def __init__(self, session: Session):
        self.session = session
        
    def add_many(self, documents: list[dict]) -> int:
        added = 0
        for document in documents:
            item = Document(keyword_id=document["keyword_id"], 
                                source=document["source"],
                                external_id=document["external_id"],
                                content=document["content"],
                                url=document["url"],
                                title=document.get("title"),
                                author=document.get("author"),
                                published_at=document["published_at"])
            item.content_hash = hashlib.sha256(document["content"].encode("utf-8")).hexdigest()
            try:
                self.session.add(item)
                self.session.commit()
                added += 1
            except IntegrityError as e:
                self.session.rollback()
                logger.debug("document respins: %s", e)
        rejected = len(documents) - added
        if rejected:
            logger.info("add_many: %d din %d documente respinse (duplicate)", rejected, len(documents))
        return added

    def get_unscored(self, model_name: str, limit: int = 100):
        query = select(Document.id, Document.content)
        # model filter goes in ON, not WHERE, to keep docs scored by other models
        query = query.outerjoin(Sentiment, and_(Sentiment.document_id == Document.id, Sentiment.model_name == model_name))
        query = query.where(Sentiment.id.is_(None))
        query = query.order_by(Document.id)
        query = query.limit(limit)
        result = self.session.execute(query).all()
        rows = []
        for row in result:
            rows.append(row)
        return rows
    
    def _mentions_query(self, columns, model_name, term, label, source, date_from, date_to):
        query = (
            select(*columns)
            .select_from(Document)
            .join(Sentiment, and_(Sentiment.document_id == Document.id, Sentiment.model_name == model_name))
            .join(Keyword, Keyword.id == Document.keyword_id)
        )
        
        if term is not None:
            query = query.where(Keyword.term == term)
        if label is not None:
            query = query.where(Sentiment.label == label)
        if source is not None:
            query = query.where(Document.source == source)
        if date_from is not None:
            query = query.where(Document.published_at >= date_from)
        if date_to is not None:
            query = query.where(Document.published_at < date_to)
        return query
    
    def list_mentions(self, model_name, term=None, label=None, source=None, date_from=None, date_to=None, limit=20, offset=0, order="recent") -> list[dict]:
        query = self._mentions_query(
            (Document, Sentiment, Keyword.term),
            model_name, term, label, source, date_from, date_to,
        )
        if order == "confidence":
            query = query.order_by(Sentiment.confidence.desc(), Document.id.desc())
        else:
            query = query.order_by(Document.published_at.desc(), Document.id.desc())
        query = query.limit(limit).offset(offset)
        
        results = []
        for doc, sentiment, keyword_term in self.session.execute(query).all():
            results.append({
                "id": doc.id,
                "term": keyword_term,
                "source": doc.source,
                "title": doc.title,
                "content": doc.content,
                "url": doc.url,
                "author": doc.author,
                "published_at": doc.published_at,
                "label": sentiment.label,
                "confidence": sentiment.confidence,
                "model": sentiment.model_name,
            })
        return results
    
    def count_mentions(self, model_name, term=None, label=None, source=None, date_from=None, date_to=None) -> int:
        query = self._mentions_query(
            (func.count(Document.id),),
            model_name, term, label, source, date_from, date_to,
        )
        return self.session.execute(query).scalar_one()
            
    

class SentimentRepository:
    def __init__(self, session: Session):
        self.session = session
        
    def add_many(self, sentiments: list[dict]) -> int:
        added = 0
        for sentiment in sentiments:
            item = Sentiment(document_id=sentiment["document_id"],
                             model_name=sentiment["model_name"],
                             label=sentiment["label"],
                             confidence=sentiment["confidence"],
                             positive=sentiment["probs"]["positive"],
                             neutral=sentiment["probs"]["neutral"],
                             negative=sentiment["probs"]["negative"])
            try:
                self.session.add(item)
                self.session.commit()
                added += 1
            except IntegrityError as e:
                self.session.rollback()
                logger.debug("sentiment respins: %s", e)
        rejected = len(sentiments) - added
        if rejected:
            logger.info("add_many: %d din %d sentimente respinse (duplicate)", rejected, len(sentiments))
        return added


class PipelineRunRepository:
    def __init__(self, session: Session):
        self.session = session

    def start_run(self, keyword_id) -> int:
        run = PipelineRun(keyword_id=keyword_id)
        self.session.add(run)
        self.session.commit()
        return run.id

    def finish_run(self, run_id, fetched, inserted, error=None):
        run = self.session.get(PipelineRun, run_id)
        run.finished_at = utcnow()
        run.fetched = fetched
        run.inserted = inserted
        run.error = error
        self.session.commit()
    
    def list_recent(self, limit: int = 20, term: str | None = None) -> list[dict]:
        query = select(PipelineRun, Keyword.term).join(
            Keyword, PipelineRun.keyword_id == Keyword.id
        )
        if term is not None:
            query = query.where(Keyword.term == term)
        query = query.order_by(PipelineRun.started_at.desc(), PipelineRun.id.desc())
        query = query.limit(limit)
        
        results = []
        for run, keyword_term in self.session.execute(query).all():
            if run.finished_at is None:
                status = "running"
            elif run.error is not None:
                status = "failed"
            else:
                status = "success"
            results.append({
                "id": run.id,
                "term": keyword_term,
                "started_at": run.started_at,
                "finished_at": run.finished_at,
                "status": status,
                "fetched": run.fetched,
                "inserted": run.inserted,
                "error": run.error,
            })
        return results


class StatsRepository:
    def __init__(self, session: Session):
        self.session = session

    def _query(self, columns, model_name, term, source, date_from, date_to):
        query = (
            select(*columns)
            .select_from(Document)
            .join(Sentiment, and_(Sentiment.document_id == Document.id, Sentiment.model_name == model_name))
            .join(Keyword, Keyword.id == Document.keyword_id)
        )
        if term is not None:
            query = query.where(Keyword.term == term)
        if source is not None:
            query = query.where(Document.source == source)
        if date_from is not None:
            query = query.where(Document.published_at >= date_from)
        if date_to is not None:
            query = query.where(Document.published_at < date_to)
        return query

    def timeline(self, model_name, term=None, source=None, date_from=None, date_to=None) -> list[dict]:
        day = func.date(Document.published_at)
        query = self._query(
            (day.label("day"),
            func.avg(Sentiment.positive - Sentiment.negative).label("avg_sentiment"),
            func.count(Document.id).label("volume")),
            model_name, term, source, date_from, date_to,
        )
        query = query.group_by(day).order_by(day)
        return [
            {"date": str(r.day), "avg_sentiment": r.avg_sentiment, "count": r.volume}
            for r in self.session.execute(query).all()
        ]
        
    def distribution(self, model_name, term=None, source=None, date_from=None, date_to=None) -> dict:
        query = self._query(
            (Sentiment.label, func.count(Document.id)),
            model_name, term, source, date_from, date_to,
        )
        query = query.group_by(Sentiment.label)
        counts = {"positive": 0, "neutral": 0, "negative": 0}
        for label, n in self.session.execute(query).all():
            counts[label] = n
        return {"total": sum(counts.values()), "counts": counts}
    
    def top_mentions(self, model_name, label, limit=5, term=None, source=None, date_from=None, date_to=None) -> list[dict]:
        return DocumentRepository(self.session).list_mentions(
            model_name, term=term, label=label, source=source, date_from=date_from, date_to=date_to, limit=limit, order="confidence",
        )