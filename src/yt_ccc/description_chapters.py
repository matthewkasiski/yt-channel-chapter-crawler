import logging
import re

from .models import ChapterEntry, Timestamp, Video

logger = logging.getLogger(__name__)

# Timestamp prefix examples: "1:02 intro", "01:02 intro",
# "01:02:03 main topic", "00:01:02.500 title", "00:01 - intro", "01:02:03".
TIMESTAMP_PATTERN = re.compile(
    r"^\s*(?P<timestamp>\d+:\d{2}(?::\d{2})?)(?:\.\d+)?(?=\s|$|[-–—|,]|:(?!\d))"  # noqa: RUF001
)


def parse_timestamp(line: str) -> tuple[Timestamp, str] | None:
    """Parse a timestamped description line.

    Accepts MM:SS and HH:MM:SS prefixes. Returns the parsed timestamp
    and the remaining description text. Returns None if the line does
    not begin with a valid timestamp.
    """
    match = TIMESTAMP_PATTERN.match(line)
    if match is None:
        return None

    raw_timestamp = match.group("timestamp")
    try:
        parts = [int(part) for part in raw_timestamp.split(":")]
    except ValueError:
        return None

    if len(parts) == 2:
        minutes, seconds = parts
        hours, minutes = divmod(minutes, 60)
    else:
        hours, minutes, seconds = parts

    try:
        timestamp = Timestamp(
            hours=hours,
            minutes=minutes,
            seconds=seconds,
        )
    except ValueError:
        return None

    description = line[match.end() :].lstrip(" \t-–—:|,").strip()  # noqa: RUF001
    return timestamp, description


def extract_chapter_entries(video: Video) -> list[ChapterEntry]:
    chapter_entries: list[ChapterEntry] = []

    for line in video.description.splitlines():
        parsed = parse_timestamp(line)
        if parsed is None:
            logger.debug(
                "Skipped line (no time prefix) in video: %r [%s]: %r",
                video.title,
                video.video_id,
                line,
            )
            continue

        timestamp, text = parsed
        if not text:
            logger.warning(
                "Skipping timestamp-only line in video: %r [%s]",
                video.title,
                video.video_id,
            )
            continue

        chapter_entries.append(
            ChapterEntry(
                video_id=video.video_id,
                timestamp=timestamp,
                text=text,
            )
        )

    return chapter_entries
