# yt-channel-chapter-crawler

Crawl YouTube channel uploads and collect timestamped chapter lines from video descriptions into one JSON dataset.

## Roadmap
- **Key moments**: the YouTube Data API exposes no chapters or key-moments field today; revisit if the public API ever supports them.

## Usage

Install the package and run the crawler:

```sh
make install-dev
uv run yt-ccc -c <channel_id> -a <api_key> -o dataset.json
```

- Pass `-c` more than once to crawl several channels.
- If you omit `-a`, the tool reads the key from the `YT_CRAWL_YT_API_KEY` environment variable.
- The default output path is `dataset.json`.
- When no chapter entries are found, the tool keeps the existing output file and exits with an error. Pass `--allow-empty` to write an empty dataset instead.
- Pass `--keep-videos-without-chapters` to keep videos that have no chapter entries. The dataset keeps their `video_id` and `video_title` with an empty `chapter_entries` list.

## Resources

- YouTube Data API Overview: https://developers.google.com/youtube/v3/getting-started
- Create your own API Key: https://console.developers.google.com/apis/credentials
- Find a channel id: https://www.ytmaxer.com/tools/channel-id
