import csv
from pathlib import Path

import pytest

from app.nlp.analyzer import DEFAULT_MODEL, SentimentAnalyzer

# see notebooks/evaluare.ipynb: DEFAULT_MODEL scores 0.57, always-"neutral" baseline is 0.44
MIN_ACCURACY = 0.50

DATA_PATH = Path(__file__).resolve().parent.parent / "notebooks" / "data" / "annotated.csv"
BATCH_SIZE = 16


def load_annotated():
    with open(DATA_PATH, newline="", encoding="utf-8") as f:
        rows = [row for row in csv.DictReader(f) if row["text"]]
    texts = [row["text"] for row in rows]
    labels = [row["label"].strip().lower() for row in rows]
    return texts, labels


@pytest.mark.slow
def test_default_model_accuracy():
    if not DATA_PATH.exists():
        pytest.skip(f"{DATA_PATH} not found")

    texts, labels = load_annotated()
    analyzer = SentimentAnalyzer(DEFAULT_MODEL)

    predictions = []
    for i in range(0, len(texts), BATCH_SIZE):
        for result in analyzer.analyze(texts[i:i + BATCH_SIZE]):
            predictions.append(result["label"])

    correct = sum(1 for p, t in zip(predictions, labels) if p == t)
    accuracy = correct / len(labels)
    assert accuracy >= MIN_ACCURACY, (
        f"{DEFAULT_MODEL}: accuracy {accuracy:.2f} < {MIN_ACCURACY} on {len(labels)} texts"
    )
