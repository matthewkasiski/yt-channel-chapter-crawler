import argparse
import importlib.metadata
import logging
import os

from .crawler import EmptyDatasetError, run
from .youtube_api import YouTubeAPIError

logger = logging.getLogger(__name__)


def _get_version() -> str:
    try:
        return importlib.metadata.version("yt-ccc")
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


class _VersionAction(argparse.Action):
    def __init__(self, option_strings, dest=argparse.SUPPRESS, **kwargs):
        super().__init__(option_strings, dest, nargs=0, **kwargs)

    def __call__(self, parser, namespace, values, option_string=None):
        print(_get_version())
        parser.exit()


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
        "--fallback-to-yt-dlp",
        action="store_true",
        help="Use yt-dlp to get chapters for videos without chapters in the description",
    )
    parser.add_argument(
        "--skip-shorts",
        action="store_true",
        help="Skip videos with a duration of 180 seconds or less (Shorts); set YT_CRAWL_SHORTS_MAX_SECONDS to change the limit",
    )
    parser.add_argument(
        "--version",
        action=_VersionAction,
        help="Show version and exit",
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
            fallback_to_yt_dlp=args.fallback_to_yt_dlp,
            skip_shorts=args.skip_shorts,
        )
    except (YouTubeAPIError, EmptyDatasetError, OSError) as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    cli()
