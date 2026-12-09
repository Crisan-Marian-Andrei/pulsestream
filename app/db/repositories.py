import hashlib

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import Document, Keyword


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