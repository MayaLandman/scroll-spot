# 0006. Reach Google Maps lists through links and the user's own browser

**Status:** Accepted

## Context
The goal is for places to end up in the user's own Google Maps lists, where they already plan trips. Google Maps has no public API for saved lists and no OAuth scope that grants access to them. Writing to them from a server would mean storing a user's Google session, which is fragile and not acceptable for security.

## Decision
- **Now:** every place has a Google Maps link that opens the exact place, ready to save in one tap. Results also export as KML for Google My Maps, which does have an official import.
- **Next:** a guided "add to Google Maps" mode that walks through the places one at a time.
- **Later:** a browser extension that works inside the user's own signed-in Google Maps tab, so no credentials ever leave their browser.

## Consequences
- No Google credentials are stored anywhere.
- Saving is still a tap per place until the extension exists. This is the main product gap and the reason the extension is on the roadmap.
