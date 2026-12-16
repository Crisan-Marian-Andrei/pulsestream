import re
from pathlib import Path

import pandas as pd

DATA = Path("notebooks/data")
SEED = 42

def normalize(text: str) -> str:
    text = re.sub(r"[^\w\s]", "", text.lower())
    return " ".join(text.split())

def group(row) -> str:
    if row["source"] == "google_news":
        return "news"
    if row["words"] <= 15:
        return "hn_short"
    if row["words"] > 300:
        return "hn_long"
    return "hn_medium"

news = pd.read_csv(DATA / "news_sample.csv")
hn = pd.read_csv(DATA / "hn_sample.csv")
df = pd.concat([news, hn], ignore_index=True)

df["key"] = df["text"].map(normalize)
df = df.drop_duplicates(subset="key").reset_index(drop=True)
df["words"] = df["text"].str.split().str.len()
df["group"] = df.apply(group, axis=1)

parts = [
    df[df["group"] == "news"].groupby("keyword").sample(n=12, random_state=SEED),
    df[df["group"] == "hn_short"].sample(n=16, random_state=SEED),
    df[df["group"] == "hn_medium"].sample(n=33, random_state=SEED),
    df[df["group"] == "hn_long"].sample(n=3, random_state=SEED),
]
chosen = pd.concat(parts).sample(frac=1, random_state=SEED)

to_annotate = chosen[["text"]].copy()
to_annotate["label"] = ""
to_annotate.to_csv(DATA / "to_annotate.csv", index=False)

chosen[["text", "source", "keyword", "group"]].to_csv(DATA / "annotation_meta.csv", index=False)
df.drop(chosen.index).drop(columns=["key", "words"]).to_csv(DATA / "annotation_pool.csv", index=False)

print(len(chosen), "chosen texts")
print(chosen["group"].value_counts())