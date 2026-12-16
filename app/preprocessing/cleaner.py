import re
from bs4 import BeautifulSoup


def clean_text(text: str) -> str:
    text = BeautifulSoup(text, "html.parser").get_text(" ")
    text = re.sub(r"https?://\S+", "", text)
    text = " ".join(text.split())
    return text
