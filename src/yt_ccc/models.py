"""Canonical data models for YouTube chapter entries."""

from dataclasses import dataclass

SECONDS_PER_MINUTE = 60
MINUTES_PER_HOUR = 60
SECONDS_PER_HOUR = SECONDS_PER_MINUTE * MINUTES_PER_HOUR
MIN_COMPONENT_VALUE = 0
TIMESTAMP_COMPONENT_WIDTH = 2


@dataclass(frozen=True)
class Timestamp:
    """A non-negative timestamp represented as hours, minutes, and seconds."""

    hours: int
    minutes: int
    seconds: int

    def __post_init__(self) -> None:
        if self.hours < MIN_COMPONENT_VALUE:
            raise ValueError("hours must be non-negative")
        if not MIN_COMPONENT_VALUE <= self.minutes < MINUTES_PER_HOUR:
            raise ValueError("minutes must be between 0 and 59")
        if not MIN_COMPONENT_VALUE <= self.seconds < SECONDS_PER_MINUTE:
            raise ValueError("seconds must be between 0 and 59")

    @property
    def total_seconds(self) -> int:
        """Return the timestamp as total seconds from the start of the video."""
        return (
            self.hours * SECONDS_PER_HOUR
            + self.minutes * SECONDS_PER_MINUTE
            + self.seconds
        )

    def __str__(self) -> str:
        """Format the timestamp as HH:MM:SS."""
        return (
            f"{self.hours:0{TIMESTAMP_COMPONENT_WIDTH}d}:"
            f"{self.minutes:0{TIMESTAMP_COMPONENT_WIDTH}d}:"
            f"{self.seconds:0{TIMESTAMP_COMPONENT_WIDTH}d}"
        )


@dataclass(frozen=True)
class ChapterEntry:
    """A timestamped line extracted from a video's description."""

    video_id: str
    video_title: str
    timestamp: Timestamp
    text: str
    source_line: str | None = None

    def __post_init__(self) -> None:
        if not self.video_id:
            raise ValueError("video_id must not be empty")
        if not self.video_title:
            raise ValueError("video_title must not be empty")

    @property
    def youtube_url(self) -> str:
        """Return a YouTube URL that opens at this chapter's timestamp."""
        return (
            f"https://www.youtube.com/watch?v={self.video_id}"
            f"&t={self.timestamp.total_seconds}s"
        )

    # TODO: Add and test `"video_url": self.youtube_url`
    def to_dict(self) -> dict[str, str | int | None]:
        """Serialize the entry to a JSON-compatible dictionary."""
        return {
            "video_id": self.video_id,
            "video_title": self.video_title,
            "text": self.text,
            "hours": self.timestamp.hours,
            "minutes": self.timestamp.minutes,
            "seconds": self.timestamp.seconds,
            "source_line": self.source_line,
        }
