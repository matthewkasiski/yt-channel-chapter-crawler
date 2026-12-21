# Nested dataset shape with canonical field organization

The dataset began as a flat array of chapter entries, which repeated `video_id`, `video_title`, `channel_id`, and `channel_title` on every entry. The dataset is a single static JSON file fetched and parsed by a browser, so duplication and file size are constrained. We decided to nest the dataset as channel → video → entry, so channel and video metadata appears exactly once, and to serialize it minified (`separators=(",", ":")`).

Fields within each object are organized canonically — identifiers first, human-readable labels next, then content and provenance, derived values last, nested collections last:

- **Channel**: `channel_id`, `channel_title`, `videos`
- **Video**: `video_id`, `video_title`, `chapter_entries`
- **Chapter entry**: `timestamp` (`HH:MM:SS`), `total_seconds`, `text`, `youtube_url`

## Considered Options

- **Keep the flat array**: simplest for the client, but repeats ~100 bytes of metadata per entry (~157 KB of duplication at realistic scale), against the small-file constraint.
- **Two-level video → entry**: removes video duplication but still repeats `channel_id`/`channel_title` on every video of a channel.
- **Fully normalized side-tables** (`{channels, videos, entries}` with ID references): smallest file, but pushes join logic onto the static client for no meaningful further gain.

## Consequences

The search client flattens the tree into its search index at load time (trivial for a few thousand entries). New fields slot into the canonical order without reshaping the file.
