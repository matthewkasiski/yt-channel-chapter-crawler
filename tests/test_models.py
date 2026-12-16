import pytest

from yt_ccc.models import ChapterEntry, Timestamp


@pytest.mark.parametrize(
    ("hours", "minutes", "seconds", "expected_total_seconds"),
    [
        (0, 0, 0, 0),
        (0, 0, 59, 59),
        (0, 1, 0, 60),
        (0, 59, 59, 3_599),
        (1, 0, 0, 3_600),
        (1, 2, 3, 3_723),
        (100, 0, 0, 360_000),
    ],
)
def test_timestamp_total_seconds(
    hours: int,
    minutes: int,
    seconds: int,
    expected_total_seconds: int,
) -> None:
    timestamp = Timestamp(hours=hours, minutes=minutes, seconds=seconds)

    assert timestamp.total_seconds == expected_total_seconds


@pytest.mark.parametrize(
    ("hours", "minutes", "seconds", "expected"),
    [
        (0, 0, 0, "00:00:00"),
        (0, 1, 2, "00:01:02"),
        (1, 2, 3, "01:02:03"),
        (100, 0, 0, "100:00:00"),
    ],
)
def test_timestamp_string_format(
    hours: int,
    minutes: int,
    seconds: int,
    expected: str,
) -> None:
    timestamp = Timestamp(hours=hours, minutes=minutes, seconds=seconds)

    assert str(timestamp) == expected


@pytest.mark.parametrize(
    ("hours", "minutes", "seconds"),
    [
        (-1, 0, 0),
        (0, -1, 0),
        (0, 60, 0),
        (0, 0, -1),
        (0, 0, 60),
    ],
)
def test_timestamp_rejects_invalid_components(
    hours: int,
    minutes: int,
    seconds: int,
) -> None:
    with pytest.raises(ValueError):
        Timestamp(hours=hours, minutes=minutes, seconds=seconds)


def test_timestamp_is_immutable() -> None:
    timestamp = Timestamp(hours=1, minutes=2, seconds=3)

    with pytest.raises(AttributeError):
        timestamp.hours = 4  # type: ignore[misc]


def test_chapter_entry_accepts_optional_source_line() -> None:
    entry = ChapterEntry(
        video_id="abc123",
        video_title="Example video",
        timestamp=Timestamp(hours=0, minutes=1, seconds=23),
        text="Introduction",
    )

    assert entry.source_line is None


def test_chapter_entry_rejects_empty_video_id() -> None:
    with pytest.raises(ValueError, match="video_id must not be empty"):
        ChapterEntry(
            video_id="",
            video_title="Example video",
            timestamp=Timestamp(hours=0, minutes=0, seconds=0),
            text="Introduction",
        )


def test_chapter_entry_rejects_empty_video_title() -> None:
    with pytest.raises(ValueError, match="video_title must not be empty"):
        ChapterEntry(
            video_id="abc123",
            video_title="",
            timestamp=Timestamp(hours=0, minutes=0, seconds=0),
            text="Introduction",
        )


def test_chapter_entry_youtube_url_uses_total_seconds() -> None:
    entry = ChapterEntry(
        video_id="abc123",
        video_title="Example video",
        timestamp=Timestamp(hours=1, minutes=2, seconds=3),
        text="Introduction",
    )

    assert entry.youtube_url == ("https://www.youtube.com/watch?v=abc123&t=3723s")


def test_chapter_entry_serializes_all_fields() -> None:
    entry = ChapterEntry(
        video_id="abc123",
        video_title="Example video",
        timestamp=Timestamp(hours=1, minutes=2, seconds=3),
        text="Introduction",
        source_line="01:02:03 Introduction",
    )

    assert entry.to_dict() == {
        "video_id": "abc123",
        "video_title": "Example video",
        "hours": 1,
        "minutes": 2,
        "seconds": 3,
        "text": "Introduction",
        "source_line": "01:02:03 Introduction",
    }


def test_chapter_entry_serializes_missing_source_line_as_none() -> None:
    entry = ChapterEntry(
        video_id="abc123",
        video_title="Example video",
        timestamp=Timestamp(hours=0, minutes=0, seconds=0),
        text="Introduction",
    )

    assert entry.to_dict() == {
        "video_id": "abc123",
        "video_title": "Example video",
        "hours": 0,
        "minutes": 0,
        "seconds": 0,
        "text": "Introduction",
        "source_line": None,
    }


def test_chapter_entry_is_immutable() -> None:
    entry = ChapterEntry(
        video_id="abc123",
        video_title="Example video",
        timestamp=Timestamp(hours=0, minutes=0, seconds=0),
        text="Introduction",
    )

    with pytest.raises(AttributeError):
        entry.video_id = "different-id"  # type: ignore[misc]
