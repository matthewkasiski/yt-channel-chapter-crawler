# YouTube Channel Chapter Crawler

Crawls YouTube channel video descriptions and extracts every timestamped line into the dataset that the companion search app loads.

## Language

Terms are sorted alphabetically (case-insensitive).

**Auto-generated chapter**:
A chapter that YouTube creates for a **video** when the description has no chapter lines. It exists only in YouTube's watch page and player data, not in the description text.
_Avoid_: AI chapter, automatic chapter

**Chapter entry**:
A timestamped chapter of a **video**: either a line in the video description that starts with a timestamp in `MM:SS` or `HH:MM:SS` form and has text content after it, or an **auto-generated chapter**. A single **video** produces any number of chapter entries.
_Avoid_: chapter (YouTube's stricter on-player concept), key moment

**Dataset**:
The complete, self-contained collection of **chapter entries** extracted from a crawl, such that a client can search it without any further lookups.
_Avoid_: output, results

**Live stream**:
A **video** broadcast in real time. Its duration is unknown while it is live, so a **live stream** is never treated as a **short video**.
_Avoid_: live video, stream

**Members-first video**:
A **video** that channel members can watch before it becomes public. While it is in early access, only members can watch it, so it is a **members-only video** at that time.
_Avoid_: early access video, member preview

**Members-only video**:
A **video** that only channel members can watch. It never becomes public.
_Avoid_: member-only video, member exclusive, paid video

**Short video**:
A YouTube video in the Shorts format. YouTube does not label Shorts in its API, so a **video** is treated as a **short video** only by its duration.
_Avoid_: short, YouTube short, clip

**Timestamp**:
The position within a **video** at which a **chapter entry** occurs, expressed in hours, minutes, and seconds. The **dataset** carries it both as an `HH:MM:SS` string, for display, and as a total number of seconds, for ordering.

**Video**:
A YouTube upload that belongs to one channel. A **video** can have **chapter entries** in its description, or get **auto-generated chapters** from YouTube.
_Avoid_: clip, item
