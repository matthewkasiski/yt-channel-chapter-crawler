import pytest

from yt_ccc.models import Channel, ChapterEntry, Timestamp, Video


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


def test_channel_holds_metadata() -> None:
    channel = Channel(title="Example channel", uploads_playlist_id="UPLOADS")

    assert channel.title == "Example channel"
    assert channel.uploads_playlist_id == "UPLOADS"


def test_channel_is_immutable() -> None:
    channel = Channel(title="Example channel", uploads_playlist_id="UPLOADS")

    with pytest.raises(AttributeError):
        channel.title = "different-title"  # type: ignore[misc]


def test_video_holds_api_fields() -> None:
    video = Video(
        video_id="abc123",
        title="Example video",
        description="00:01 intro",
    )

    assert video.video_id == "abc123"
    assert video.title == "Example video"
    assert video.description == "00:01 intro"


def test_video_is_immutable() -> None:
    video = Video(
        video_id="abc123",
        title="Example video",
        description="00:01 intro",
    )

    with pytest.raises(AttributeError):
        video.video_id = "different-id"  # type: ignore[misc]


def test_chapter_entry_rejects_empty_video_id() -> None:
    with pytest.raises(ValueError, match="video_id must not be empty"):
        ChapterEntry(
            video_id="",
            timestamp=Timestamp(hours=0, minutes=0, seconds=0),
            text="Introduction",
        )


def test_chapter_entry_rejects_empty_text() -> None:
    with pytest.raises(ValueError, match="text must not be empty"):
        ChapterEntry(
            video_id="abc123",
            timestamp=Timestamp(hours=0, minutes=0, seconds=0),
            text="",
        )


def test_chapter_entry_youtube_url_uses_total_seconds() -> None:
    entry = ChapterEntry(
        video_id="abc123",
        timestamp=Timestamp(hours=1, minutes=2, seconds=3),
        text="Introduction",
    )

    assert entry.youtube_url == "https://www.youtube.com/watch?v=abc123&t=3723s"


def test_chapter_entry_serializes_all_fields_in_canonical_order() -> None:
    entry = ChapterEntry(
        video_id="abc123",
        timestamp=Timestamp(hours=1, minutes=2, seconds=3),
        text="Introduction",
    )

    assert entry.to_dict() == {
        "timestamp": "01:02:03",
        "total_seconds": 3723,
        "text": "Introduction",
        "youtube_url": "https://www.youtube.com/watch?v=abc123&t=3723s",
    }
    assert list(entry.to_dict()) == [
        "timestamp",
        "total_seconds",
        "text",
        "youtube_url",
    ]


def test_chapter_entry_is_immutable() -> None:
    entry = ChapterEntry(
        video_id="abc123",
        timestamp=Timestamp(hours=0, minutes=0, seconds=0),
        text="Introduction",
    )

    with pytest.raises(AttributeError):
        entry.video_id = "different-id"  # type: ignore[misc]
