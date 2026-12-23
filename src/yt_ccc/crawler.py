import json
import logging
import os
import re

from .models import ChapterEntry, Timestamp
from .youtube_api import get_channel, get_videos_in_channel

logger = logging.getLogger(__name__)

TIMESTAMP_PATTERN = re.compile(
    r"^\s*(?P<timestamp>\d+:\d{2}(?::\d{2})?)(?:\.\d+)?(?=\s|$|[-–—|,]|:(?!\d))"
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

    description = line[match.end() :].lstrip(" \t-–—:|,").strip()
    return timestamp, description


def run(channel_ids: list[str], api_key: str, output_file: str) -> None:
    """Collect chapter entries from the videos in the given channels."""
    dataset: list[dict[str, object]] = []

    for channel_id in channel_ids:
        logger.info(
            "Gathering uploaded videos and live streams for %r",
            channel_id,
        )
        channel = get_channel(api_key=api_key, channel_id=channel_id)
        videos = get_videos_in_channel(
            api_key=api_key,
            playlist_id=channel.uploads_playlist_id,
        )

        logger.info("Processing video descriptions")
        video_objects: list[dict[str, object]] = []

        for video in videos:
            logger.info("Processing video: %r", video.title)
            chapter_entries: list[ChapterEntry] = []

            for line in video.description.splitlines():
                parsed = parse_timestamp(line)
                if parsed is None:
                    logger.debug("Skipped line (no time prefix): %r", line)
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

            if not chapter_entries:
                logger.warning(
                    "No chapter entries found in description for video: %r [%s]",
                    video.title,
                    video.video_id,
                )
                continue

            video_objects.append(
                {
                    "video_id": video.video_id,
                    "video_title": video.title,
                    "chapter_entries": [entry.to_dict() for entry in chapter_entries],
                }
            )

        if video_objects:
            dataset.append(
                {
                    "channel_id": channel_id,
                    "channel_title": channel.title,
                    "videos": video_objects,
                }
            )

    logger.info("Serializing data to JSON format")
    dataset_json = json.dumps(dataset, separators=(",", ":"))

    logger.info("Writing dataset...")
    temp_file = f"{output_file}.tmp"
    with open(temp_file, "w", encoding="utf-8") as dataset_file:
        dataset_file.write(dataset_json)
    os.replace(temp_file, output_file)

    logger.info("Dataset written to %s", output_file)
