class SentimentInfo:
    def __init__(self, label: str, percentage: int):
        self.label = label
        self._percentage = percentage

    @property
    def label(self) -> str:
        return self._label

    @label.setter
    def label(self, label: str) -> None:
        self._label = label.capitalize()

    @property
    def percentage(self) -> int:
        return self._percentage

    def __str__(self) -> None:
        return f"{self.label} {self.percentage}%"