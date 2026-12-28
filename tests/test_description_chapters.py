import pytest

from yt_ccc.description_chapters import parse_timestamp
from yt_ccc.models import Timestamp


@pytest.mark.parametrize(
    ("line", "expected_timestamp", "expected_text"),
    [
        ("1:02 intro", Timestamp(hours=0, minutes=1, seconds=2), "intro"),
        ("01:02 intro", Timestamp(hours=0, minutes=1, seconds=2), "intro"),
        (
            "01:02:03 main topic",
            Timestamp(hours=1, minutes=2, seconds=3),
            "main topic",
        ),
        (
            "  01:02:03   main topic  ",
            Timestamp(hours=1, minutes=2, seconds=3),
            "main topic",
        ),
        (
            "100:00:00 start",
            Timestamp(hours=100, minutes=0, seconds=0),
            "start",
        ),
        (
            "00:01:02.500 title",
            Timestamp(hours=0, minutes=1, seconds=2),
            "title",
        ),
        (
            "00:01 - intro",
            Timestamp(hours=0, minutes=0, seconds=1),
            "intro",
        ),
        (
            "90:00 second half",
            Timestamp(hours=1, minutes=30, seconds=0),
            "second half",
        ),
    ],
)
def test_parse_timestamp(line, expected_timestamp, expected_text):
    assert parse_timestamp(line) == (expected_timestamp, expected_text)


@pytest.mark.parametrize(
    "line",
    [
        "",
        "not a timestamp",
        "01:60 intro",
        "01:02:60 intro",
        "01:02:03.",
        "01:02:03.5intro",
    ],
)
def test_parse_timestamp_returns_none_for_invalid_line(line):
    assert parse_timestamp(line) is None


def test_parse_timestamp_returns_none_for_very_long_digits():
    assert parse_timestamp("9" * 5000 + ":00 intro") is None
