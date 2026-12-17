from transformers import pipeline

MODELS = [
    "cardiffnlp/twitter-roberta-base-sentiment-latest",
    "distilbert-base-uncased-finetuned-sst-2-english",
    "j-hartmann/sentiment-roberta-large-english-3-classes",
]

for name in MODELS:
    try:
        pipe = pipeline("sentiment-analysis", model=name, top_k=None)
        print(name, "->", pipe(["I love it"])[0])
    except Exception as e:
        print(name, "-> EROARE:", type(e).__name__, str(e)[:200])