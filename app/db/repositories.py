import hashlib

from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import Document, Keyword, PipelineRun, Sentiment, utcnow


class KeywordRepository:
    def __init__(self, session: Session):
        self.session = session
        
    def add(self, term, interval_minutes) -> Keyword:
        keyword = Keyword(term=term, interval_minutes=interval_minutes)
        self.session.add(keyword)
        self.session.commit()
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
        
    def add_many(self, documents: list[dict]):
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
                print(e)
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
    

class SentimentRepository:
    def __init__(self, session: Session):
        self.session = session
        
    def add_many(self, sentiments: list[dict]):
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
                print(e)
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

    def daily_sentiment(self, keyword_id, model_name):
        day = func.date(Document.published_at).label("day")
        score = func.avg(Sentiment.positive - Sentiment.negative).label("score")
        query = select(day, score)
        query = query.join(Sentiment, Sentiment.document_id == Document.id)
        query = query.where(Document.keyword_id == keyword_id, Sentiment.model_name == model_name)
        query = query.group_by(day)
        query = query.order_by(day)
        return list(self.session.execute(query).all())

    def label_distribution(self, keyword_id, model_name):
        count = func.count(Sentiment.id).label("count")
        query = select(Sentiment.label, count)
        query = query.join(Document, Document.id == Sentiment.document_id)
        query = query.where(Document.keyword_id == keyword_id, Sentiment.model_name == model_name)
        query = query.group_by(Sentiment.label)
        query = query.order_by(Sentiment.label)
        return list(self.session.execute(query).all())

    def top_mentions(self, keyword_id, model_name, limit=10):
        query = select(Document.id, Document.title, Document.content, Document.url,
                       Sentiment.label, Sentiment.confidence)
        query = query.join(Sentiment, Sentiment.document_id == Document.id)
        query = query.where(Document.keyword_id == keyword_id, Sentiment.model_name == model_name)
        query = query.order_by(Sentiment.confidence.desc(), Document.id)
        query = query.limit(limit)
        return list(self.session.execute(query).all())
