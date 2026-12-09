import time
from datetime import datetime, timezone


def strip_publisher(title: str, publisher: str) -> str:
    suffix = " - " + publisher
    if title.endswith(suffix):
        title = title[: -len(suffix)]
    return title

def to_utc_datetime(t: time.struct_time) -> datetime:
    yr, mon, day, ho, mi, sec = t[:6]
    return datetime(
        year=yr,
        month=mon,
        day=day,
        hour=ho,
        minute=mi,
        second=sec,
        tzinfo=timezone.utc
    )