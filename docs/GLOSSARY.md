# YouTube Channel Chapter Crawler

Crawls YouTube channel video descriptions and extracts every timestamped line into the dataset that the companion search app loads.

## Language

**Chapter entry**:
Any line in a video description that starts with a timestamp in `MM:SS` or `HH:MM:SS` form and has text content after it, regardless of ordering, count, or whether YouTube would render it as a chapter. A single video produces any number of chapter entries.
_Avoid_: chapter (YouTube's stricter on-player concept), key moment

**Timestamp**:
The position within a video at which a **chapter entry** occurs, expressed in hours, minutes, and seconds. The dataset carries it both as an `HH:MM:SS` string, for display, and as a total number of seconds, for ordering.

**Dataset**:
The complete, self-contained collection of **chapter entries** extracted from a crawl, such that a client can search it without any further lookups.
_Avoid_: output, results
