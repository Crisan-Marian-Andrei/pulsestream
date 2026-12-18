class SentimentInfo:
    def __init__(self, label: str, percentage: int):
        self.label = label
        self._percentage = percentage

    @property
    def label(self):
        return self._label

    @label.setter
    def label(self, label: str):
        self._label = label.capitalize()

    @property
    def percentage(self):
        return self._percentage

    def __str__(self):
        return f"{self.label} {self.percentage}%"