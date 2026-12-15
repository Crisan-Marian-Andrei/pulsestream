from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass
class RawItem:
    source: str
    external_id: str
    url: str
    title: str
    published_at: datetime
    body: str = ""
    author: str = ""

    @property
    def text(self) -> str:
        return self.body or self.title


class BaseSource(ABC):
    name: str = ""

    @abstractmethod
    def fetch(self, keyword: str, since: datetime) -> list[RawItem]:
        pass