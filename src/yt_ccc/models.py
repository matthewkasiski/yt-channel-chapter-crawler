"""Canonical data models for channels, videos, and chapter entries."""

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
class Channel:
    """Channel metadata needed to crawl a channel's uploads."""

    title: str
    uploads_playlist_id: str


@dataclass(frozen=True)
class Video:
    """A video in a channel, as listed by the YouTube Data API."""

    video_id: str
    title: str
    description: str


@dataclass(frozen=True)
class ChapterEntry:
    """A timestamped line extracted from a video's description."""

    video_id: str
    timestamp: Timestamp
    text: str

    def __post_init__(self) -> None:
        if not self.video_id:
            raise ValueError("video_id must not be empty")
        if not self.text:
            raise ValueError("text must not be empty")

    @property
    def youtube_url(self) -> str:
        """Return a YouTube URL that opens at this chapter's timestamp."""
        return (
            f"https://www.youtube.com/watch?v={self.video_id}"
            f"&t={self.timestamp.total_seconds}s"
        )

    def to_dict(self) -> dict[str, str | int]:
        """Serialize the entry to a JSON-compatible dictionary."""
        return {
            "timestamp": str(self.timestamp),
            "total_seconds": self.timestamp.total_seconds,
            "text": self.text,
            "youtube_url": self.youtube_url,
        }
