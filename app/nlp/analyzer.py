import os
import threading

DEFAULT_MODEL = "cardiffnlp/twitter-roberta-base-sentiment-latest"


def create_pipeline(model_name):
    # lazy import: transformers/torch are heavy
    from transformers import pipeline

    return pipeline(
        "sentiment-analysis",
        model=model_name,
        top_k=None,
        truncation=True,
        max_length=512,
        batch_size=16,
    )


def normalize(scores):
    probs = {"positive": 0.0, "neutral": 0.0, "negative": 0.0}
    for item in scores:
        label = item["label"].lower()
        if label not in probs:
            raise ValueError("unknown label: " + item["label"])
        probs[label] = float(item["score"])

    best = "positive"
    for label in probs:
        if probs[label] > probs[best]:
            best = label
    return {"label": best, "confidence": probs[best], "probs": probs}


class SentimentAnalyzer:
    def __init__(self, model_name=None):
        if model_name is None:
            model_name = os.environ.get("SENTIMENT_MODEL", DEFAULT_MODEL)
        self.model_name = model_name
        self._pipeline = None
        self._lock = threading.Lock()

    def _get_pipeline(self):
        if self._pipeline is None:
            with self._lock:
                # another thread may have loaded it while we waited
                if self._pipeline is None:
                    self._pipeline = create_pipeline(self.model_name)
        return self._pipeline

    def analyze(self, texts: list[str]) -> list[dict]:
        if not texts:
            return []
        outputs = self._get_pipeline()(list(texts))
        results = []
        for scores in outputs:
            results.append(normalize(scores))
        return results


analyzer = SentimentAnalyzer()
