# yt-channel-chapter-crawler

[![Test](https://github.com/matthewkasiski/yt-channel-chapter-crawler/actions/workflows/test.yml/badge.svg)](https://github.com/matthewkasiski/yt-channel-chapter-crawler/actions/workflows/test.yml)
[![PyPI](https://img.shields.io/pypi/v/yt-ccc.svg)](https://pypi.org/project/yt-ccc/)
[![Python](https://img.shields.io/pypi/pyversions/yt-ccc.svg)](https://pypi.org/project/yt-ccc/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Crawl YouTube channel uploads and collect timestamped chapter lines from video descriptions into one self-contained JSON dataset for a companion search app.

## Features

- Crawl one or more channels by channel ID.
- Extract chapter lines in `MM:SS` or `HH:MM:SS` form from each video description.
- Optionally fall back to yt-dlp chapters when a video description has no chapter lines.
- Optionally skip short videos with `--skip-shorts`.
- Write one nested, minified JSON dataset: channel -> video -> chapter entry.
- Retry rate-limited and transient YouTube API failures.
- Stop safely on `SIGTERM` or `SIGINT` and keep the chapters collected so far.
- Never overwrite an existing dataset with an empty or smaller result unless you ask.

## Quick start

Requires Python 3.12 or later and a YouTube Data API key.

```sh
pip install yt-ccc
export YT_CCC_YT_API_KEY=<api_key>
yt-ccc -c <channel_id> -o dataset.json
```

Or with `uv`:

```sh
export YT_CCC_YT_API_KEY=<api_key>
uv run yt-ccc -c <channel_id> -o dataset.json
```

## Usage

```text
yt-ccc -c CHANNEL_ID [-c CHANNEL_ID ...] \
  [-o OUTPUT_FILE] \
  [--allow-empty] \
  [--allow-smaller-output] \
  [--keep-videos-without-chapters] \
  [--fallback-to-yt-dlp] \
  [--skip-shorts] \
  [--version]
```

| Option | Description |
| --- | --- |
| `-c`, `--yt-channel-id` | Channel ID to crawl. Repeat to crawl several channels. Required. The old `--yt_channel_id` form is also accepted. |
| `-o`, `--output-file` | Output JSON file path. Default: `dataset.json`. The old `--output_file` form is also accepted. |
| `--allow-smaller-output` | Write the output file even when it is smaller than the existing file. |
| `--keep-videos-without-chapters` | Keep videos with no chapter entries, with an empty `chapter_entries` list. |
| `--fallback-to-yt-dlp` | Use yt-dlp to get chapters for videos with no chapter lines in the description. |
| `--skip-shorts` | Leave out short videos: videos with a duration of 180 seconds or less, the YouTube Shorts maximum. Set `YT_CCC_SHORTS_MAX_SECONDS` to change the limit. |
| `--version` | Print the version and exit. |

### Environment variables

| Variable | Description |
| --- | --- |
| `YT_CCC_YT_API_KEY` | YouTube Data API key. Required. The key is read from the environment, not from command-line arguments. |
| `YT_CCC_YTDLP_WORKERS` | Number of parallel yt-dlp workers when `--fallback-to-yt-dlp` is given. Must be from `1` to `8`. Default: `2`. |
| `YT_CCC_SHORTS_MAX_SECONDS` | Short video duration limit in seconds when `--skip-shorts` is given. Default: `180`. |

The old `YT_CRAWL_*` names are accepted as fallbacks, but log a deprecation warning. Support ends in 2027-H2.

### Behavior notes

- A chapter line starts with a timestamp (`MM:SS` or `HH:MM:SS`) and has text after it. Timestamp-only lines are skipped.
- Videos with no chapter lines are left out of the dataset. Pass `--keep-videos-without-chapters` to keep them with their `video_id` and `video_title` and an empty `chapter_entries` list.
- With `--fallback-to-yt-dlp`, videos with no chapter lines in the description use chapters from yt-dlp instead. If yt-dlp fails or finds no chapters, the video is left out unless `--keep-videos-without-chapters` is set.
- With `--skip-shorts`, videos with a duration at or under the limit (default 180 seconds) are left out of the dataset. Videos with an unknown duration, such as live streams, stay in.
- When no chapter entries are found, the tool keeps the existing output file and exits with an error. Pass `--allow-empty` to write `[]` instead, or to write the kept videos when `--keep-videos-without-chapters` is set.
- When the new dataset is smaller than the existing output file, the tool keeps the existing file and exits with an error. Pass `--allow-smaller-output` to write the smaller dataset. `--allow-empty` also allows a smaller output.
- The output file is written atomically through a temporary file in the same directory.
- On `SIGTERM` or `SIGINT`, the tool stops new work and writes the chapters collected so far. If nothing was collected, the existing output file is unchanged. If the collected dataset is smaller than the existing file, the tool keeps the existing file and exits with an error unless `--allow-smaller-output` is given. `SIGKILL` cannot be caught.
- Releases use UTC date versioning: `YYYY.MM.DD`, with `.1`, `.2`, ... for later releases on the same day.

## Dataset format

The dataset is a JSON array of channels. Each channel holds its videos, and each video holds its chapter entries.

```json
[
  {
    "channel_id": "UC...",
    "channel_title": "Example Channel",
    "videos": [
      {
        "video_id": "dQw4w9WgXcQ",
        "video_title": "Example Video",
        "chapter_entries": [
          {
            "timestamp": "00:01:30",
            "total_seconds": 90,
            "text": "Introduction",
            "youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=90s"
          }
        ]
      }
    ]
  }
]
```

Field order follows the canonical shape in [ADR 0001](docs/adr/0001-nested-dataset-shape.md). See [docs/GLOSSARY.md](docs/GLOSSARY.md) for the definition of each term.

## Limitations and roadmap

- **Auto-generated chapters**: the YouTube Data API does not expose chapters or key moments. Without `--fallback-to-yt-dlp`, only timestamped lines in video descriptions are collected. With it, yt-dlp reads the chapters YouTube provides in its player data.
- **Short videos**: the YouTube Data API has no field that marks a Short. The request to add one, [issue 232112727](https://issuetracker.google.com/issues/232112727), is marked Infeasible. `--skip-shorts` uses the YouTube Shorts maximum of 180 seconds as a workaround, so it can leave out regular videos of 180 seconds or less. A lower `YT_CCC_SHORTS_MAX_SECONDS` value can keep Shorts that are longer.
- **Members-only videos**: the uploads playlist already leaves out members-only videos.
- **Members-first videos**: the YouTube Data API has no field that marks them today. YouTube [accepted a request](https://issuetracker.google.com/issues/577963602) to add `status.privacyStatus = "membersOnly"` and `status.membersOnlyLevelId` to videos and liveBroadcasts. When those fields become public, add a `--skip-members` flag that reads `part=status`. Members-first videos have no marker after they become public, so skipping them may never be possible.

## Resources

- [YouTube Data API overview](https://developers.google.com/youtube/v3/getting-started)
- [Create an API key](https://console.developers.google.com/apis/credentials)
- [Find a channel ID](https://www.ytmaxer.com/tools/channel-id)

## Development

```sh
make install-dev   # install package and dev dependencies
make test          # format check, lint, type check, and tests with coverage
make format        # format code with black
make lint          # check formatting and lint with ruff
make typecheck     # type check with mypy
make build         # build package distributions
```

### Git hooks

```sh
./scripts/pre-commit-install.sh
```

- `pre-commit` runs `make test`.
- `post-checkout` runs the installer when the `pre-commit` hook is missing.

Git does not copy hooks during `git clone`. Run the installer once after you clone, or use a clone wrapper or Git template to install `scripts/post-checkout`.

### Releases

CI sets the version in the project files from the UTC release date. Do not edit it by hand. To release, run the **Create release tag** workflow on `main`. A second release on the same UTC day gets a `.1`, `.2`, ... suffix. The tag starts the PyPI publish workflow.

## Contributing

Read [AGENTS.md](AGENTS.md) for the rules to follow. Open an issue before you start a large change. Run `make test` before you open a pull request.

## License

[MIT](LICENSE)
