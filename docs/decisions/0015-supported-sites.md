# 0015. The server opens only the sites it supports

**Status:** Proposed. Builds on [0013](0013-untrusted-content.md).

## Context
Anyone, a guest included, can send the server a link to analyse. yt-dlp supports about 1800 sites, and its generic extractor opens any address at all. A link to an address only the server can reach (its own network, a cloud's metadata service) was therefore requested, and a link to a channel or a playlist downloaded all of it.

## Decision
- **Links people send are read only from TikTok, Instagram and YouTube**, matched by exact domain (`download_shared_post`). Share links are followed one redirect at a time, and only within the site.
- **yt-dlp runs with an allowlist of extractors for these sites**: those that read one post. The generic one is left out, so no page or redirect can lead it elsewhere.
- **The command line is not limited.** Its user already controls the machine, and analyses local files and other sites with it.

## Consequences
- Supporting another site means adding its domain to `SITES` and its extractor to `EXTRACTORS`.
- A yt-dlp release that renames an extractor would stop that site from working. A test asks the real yt-dlp which extractor reads each kind of link, so an upgrade that does this fails in CI.
