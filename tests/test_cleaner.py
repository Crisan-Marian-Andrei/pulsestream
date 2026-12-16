from app.preprocessing.cleaner import clean_text, detect_language


def test_clean_text_removes_html():
    assert clean_text("Omg, 2 companies with a P&#x2F;E of 450.<p>Just how do you?") == "Omg, 2 companies with a P/E of 450. Just how do you?"


def test_clean_text_removes_urls():
    assert clean_text("See https://example.com/page for more") == "See for more"


def test_clean_text_normalizes_spaces():
    assert clean_text("  Tesla\n\n  stock   rises  ") == "Tesla stock rises"


def test_clean_text_is_stable():
    raw = "Omg, 2 companies with a P&#x2F;E of 450.<p>Just how do you?"
    once = clean_text(raw)
    assert clean_text(once) == once


def test_detect_language_english():
    assert detect_language("Tesla and SpaceX call off merger talks") == "en"


def test_detect_language_romanian():
    assert detect_language("Tesla și SpaceX au renunțat la fuziune") == "ro"


def test_detect_language_empty():
    assert detect_language("") == "unknown"
