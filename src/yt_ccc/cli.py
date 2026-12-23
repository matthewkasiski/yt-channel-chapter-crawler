import argparse
import importlib.metadata
import logging
import os

from .crawler import EmptyDatasetError, run
from .youtube_api import YouTubeAPIError

logger = logging.getLogger(__name__)


def build_parser():
    parser = argparse.ArgumentParser(description="Generate the dataset for the web app")
    parser.add_argument(
        "-c",
        "--yt_channel_id",
        required=True,
        action="append",
        help="YouTube Channel ID to parse (can be provided multiple times)",
    )
    parser.add_argument(
        "-a",
        "--yt_api_key",
        default=os.getenv("YT_CRAWL_YT_API_KEY"),
        required=False,
        help="Google API key; can also be set via YT_CRAWL_YT_API_KEY",
    )
    parser.add_argument(
        "-o",
        "--output_file",
        default="dataset.json",
        help="Output JSON file path",
    )
    parser.add_argument(
        "--allow-empty",
        action="store_true",
        help="Write an empty dataset when no chapter entries are found",
    )
    parser.add_argument(
        "--keep-videos-without-chapters",
        action="store_true",
        help="Include videos with no chapter entries and an empty chapter_entries list",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=importlib.metadata.version("yt-ccc"),
    )
    return parser


def cli():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    args = build_parser().parse_args()

    if not args.yt_api_key:
        logger.error("No API key (-a) provided")
        raise SystemExit(1)

    try:
        run(
            args.yt_channel_id,
            args.yt_api_key,
            args.output_file,
            allow_empty=args.allow_empty,
            keep_videos_without_chapters=args.keep_videos_without_chapters,
        )
    except (YouTubeAPIError, EmptyDatasetError, OSError) as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    cli()
