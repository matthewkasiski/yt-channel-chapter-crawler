import json
import logging
import re

from .models import ChapterEntry, Timestamp
from .youtube_api import get_videos_in_channel

logger = logging.getLogger(__name__)

TIMESTAMP_PATTERN = re.compile(r"^\s*(?P<timestamp>\d{1,2}:\d{2}(?::\d{2})?)\b")
TIMESTAMP_SEPARATOR_LENGTH = 1


def parse_timestamp(line: str) -> tuple[Timestamp, str, str] | None:
    """Parse a timestamped description line.

    Accepts MM:SS and HH:MM:SS prefixes. Returns the parsed timestamp,
    the remaining description text, and the original line. Returns None
    if the line does not begin with a valid timestamp.
    """
    match = TIMESTAMP_PATTERN.match(line)
    if match is None:
        return None

    raw_timestamp = match.group("timestamp")
    parts = [int(part) for part in raw_timestamp.split(":")]

    if len(parts) == 2:
        minutes, seconds = parts
        hours = 0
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

    description = line[match.end() + TIMESTAMP_SEPARATOR_LENGTH :].strip()
    return timestamp, description, line


def run(channel_ids: list[str], api_key: str, output_file: str) -> None:
    """Collect chapter entries from the videos in the given channels."""
    entries: list[dict[str, str | int | None]] = []

    for channel_id in channel_ids:
        logger.info(
            "Gathering uploaded videos and live streams for %r",
            channel_id,
        )
        output = get_videos_in_channel(
            api_key=api_key,
            channel_id=channel_id,
        )

        logger.info("Processing video descriptions")
        for video in output:
            video_id = video[1]
            video_title = video[2]
            description_lines = video[3].splitlines()

            logger.info("Processing video: %r", video_title)
            found_timestamp = False

            for line in description_lines:
                parsed = parse_timestamp(line)
                if parsed is None:
                    logger.debug("Skipped line (no time prefix): %r", line)
                    continue

                timestamp, text, source_line = parsed
                found_timestamp = True

                entry = ChapterEntry(
                    video_id=video_id,
                    video_title=video_title,
                    timestamp=timestamp,
                    text=text,
                    source_line=source_line,
                )
                entries.append(entry.to_dict())

            if not found_timestamp:
                logger.warning(
                    "No timestamp found in description for video: %r [%s]",
                    video_title,
                    video_id,
                )

    logger.info("Serializing data to JSON format")
    dataset = json.dumps(entries)

    logger.info("Writing dataset...")
    with open(output_file, "w", encoding="utf-8") as dataset_file:
        dataset_file.write(dataset)

    logger.info("Dataset written to %s", output_file)
