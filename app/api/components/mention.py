from datetime import datetime
from app.api.components.sentiment_info import SentimentInfo

class Mention:
    def __init__(
        self, 
        title: str, 
        description: str,
        sentiment: SentimentInfo, 
        keyword: str, 
        source: str, 
        author: str, 
        date: datetime,
        url: str
    ):
        self._title = title
        self._description = description
        self._sentiment = sentiment
        self._keyword = keyword
        self._source = source
        self._author = author
        self._date = date
        self._url = url

    @property
    def title(self) -> str:
        return self._title

    @property
    def description(self) -> str:
            return self._description

    @property
    def sentiment(self) -> SentimentInfo:
        return self._sentiment

    @property
    def keyword(self) -> str:
        return self._keyword

    @property
    def source(self) -> str:
        return self._source

    @property
    def author(self) -> str:
        return self._author

    @property
    def date(self) -> str:
        return self._date.strftime("%b %d, %H:%M")

    @property
    def url(self) -> str:
        return self._url