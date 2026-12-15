import pytest

from app.nlp import analyzer as analyzer_module
from app.nlp.analyzer import DEFAULT_MODEL, SentimentAnalyzer, normalize


class FakePipeline:
    # mimics transformers output with top_k=None
    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def __call__(self, texts):
        self.calls.append(texts)
        return [self.answers[text] for text in texts]


@pytest.fixture
def fake_create(monkeypatch):
    created = []

    def make_fake(answers):
        def fake_create_pipeline(model_name):
            pipe = FakePipeline(answers)
            created.append((model_name, pipe))
            return pipe

        monkeypatch.setattr(analyzer_module, "create_pipeline", fake_create_pipeline)
        return created

    return make_fake


THREE_CLASS = {
    "super": [
        {"label": "positive", "score": 0.9},
        {"label": "neutral", "score": 0.07},
        {"label": "negative", "score": 0.03},
    ],
    "groaznic": [
        {"label": "negative", "score": 0.8},
        {"label": "positive", "score": 0.05},
        {"label": "neutral", "score": 0.15},
    ],
    "ok": [
        {"label": "neutral", "score": 0.6},
        {"label": "negative", "score": 0.1},
        {"label": "positive", "score": 0.3},
    ],
}


def test_model_name_default(monkeypatch):
    monkeypatch.delenv("SENTIMENT_MODEL", raising=False)
    assert SentimentAnalyzer().model_name == DEFAULT_MODEL


def test_model_name_from_env(monkeypatch):
    monkeypatch.setenv("SENTIMENT_MODEL", "alt/model")
    assert SentimentAnalyzer().model_name == "alt/model"


def test_model_loads_lazily_and_once(fake_create):
    created = fake_create(THREE_CLASS)
    a = SentimentAnalyzer("m1")
    assert created == []

    a.analyze(["super"])
    a.analyze(["ok"])
    assert len(created) == 1
    assert created[0][0] == "m1"


def test_empty_list_does_not_load_model(fake_create):
    created = fake_create(THREE_CLASS)
    assert SentimentAnalyzer("m1").analyze([]) == []
    assert created == []


def test_analyze_keeps_order_and_format(fake_create):
    fake_create(THREE_CLASS)
    result = SentimentAnalyzer("m1").analyze(["groaznic", "super", "ok"])

    assert [r["label"] for r in result] == ["negative", "positive", "neutral"]
    assert result[0] == {
        "label": "negative",
        "confidence": 0.8,
        "probs": {"positive": 0.05, "neutral": 0.15, "negative": 0.8},
    }
    assert result[2]["confidence"] == 0.6


def test_two_class_model_has_zero_neutral():
    result = normalize([
        {"label": "POSITIVE", "score": 0.3},
        {"label": "NEGATIVE", "score": 0.7},
    ])
    assert result == {
        "label": "negative",
        "confidence": 0.7,
        "probs": {"positive": 0.3, "neutral": 0.0, "negative": 0.7},
    }


def test_unknown_label_raises():
    with pytest.raises(ValueError):
        normalize([{"label": "joy", "score": 1.0}])
    with pytest.raises(ValueError):
        normalize([{"label": "LABEL_0", "score": 1.0}])


def test_module_singleton_exposes_model_name():
    assert analyzer_module.analyzer.model_name
    assert analyzer_module.analyzer._pipeline is None
