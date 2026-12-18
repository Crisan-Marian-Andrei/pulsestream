from app.api.components.sentiment_info import SentimentInfo

# Key Performance Indicators Cards Models
class KPICard:
    def __init__(self, title: str, description: str, mentions: int):
        self._title = title
        self._description = description
        self._mentions = mentions

    @property
    def title(self) -> str:
        return self._title

    @property
    def description(self) -> str:
        return self._description

    @property
    def mentions(self) -> int:
        return self._mentions

    @classmethod
    def create(cls, title: str, description: str, mentions: int):
        return cls(title, description, mentions)

class MentionsKPICard(KPICard):
    @classmethod
    def create(cls, mentions):
        return cls("Total Mentions", "Total tracked documents", mentions)

class SentimentKPICard(KPICard):
    def __init__(self, title: str, description: str, percentage: int, mentions: int):
        super().__init__(title, description, mentions)
        self._percentage = percentage

    @property
    def percentage(self) -> int:
        return self._percentage

    @classmethod
    def create(cls, sentiment: SentimentInfo, mentions: int):
        description = " ".join([sentiment.label, "sentiment"])
        return cls(sentiment.label, description, sentiment.percentage, mentions)