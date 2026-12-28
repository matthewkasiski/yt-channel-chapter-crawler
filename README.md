# yt-channel-chapter-crawler

Crawl YouTube channel uploads and collect timestamped chapter lines from video descriptions into one JSON dataset.

## Roadmap
- **Key moments**: the YouTube Data API exposes no chapters or key-moments field today; revisit if the public API ever supports them.
- **Skip short videos**: the YouTube Data API exposes no field or filter that marks a video as a Short, and duration cannot tell Shorts from regular videos. Google closed the [request for a Shorts flag](https://issuetracker.google.com/issues/232112727) as "Won't Fix (Infeasible)"; revisit if the public API ever supports it.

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
- On `SIGTERM` or `SIGINT`, the tool stops new work and writes the chapters collected so far. If nothing was collected, the existing output file is not changed. `SIGKILL` cannot be caught, so it cannot save progress.

## Resources

- YouTube Data API Overview: https://developers.google.com/youtube/v3/getting-started
- Create your own API Key: https://console.developers.google.com/apis/credentials
- Find a channel id: https://www.ytmaxer.com/tools/channel-id

## Development

### Git hooks

Install the hooks:

```sh
./scripts/pre-commit-install.sh
```

- `pre-commit` runs `make test`.
- `post-checkout` runs the installer when the `pre-commit` hook is missing.

Git does not copy hooks during `git clone`. Run the installer once after you clone, or use your clone wrapper or a Git template to install `scripts/post-checkout`.

### Releases

Versions use [Date Versioning](https://date-ver.com/) in `YYYY.MM.DD` form, taken from the UTC date of the release. CI sets the version in the project files; do not edit it by hand. To release, run the "Create release tag" workflow on `main`. A second release on the same UTC day gets a `.1`, `.2`, ... suffix.

