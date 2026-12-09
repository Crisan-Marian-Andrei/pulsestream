from datetime import datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.models import Base, Document
from app.db.repositories import DocumentRepository, KeywordRepository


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

def make_item(keyword_id, external_id, content):
    return {
        "keyword_id": keyword_id,
        "source": "reddit",
        "external_id": external_id,
        "content": content,
        "url": "http://example.com",
        "published_at": datetime(2026, 1, 1),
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
    
