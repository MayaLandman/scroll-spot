# What ScrollSpot does

The features the app has today, by the way a person meets them. Read this before building something new, and update it in the same pull request when a change is one a user would notice. [CHANGELOG.md](../CHANGELOG.md) keeps the history, including features removed on purpose, and [architecture.md](architecture.md) explains how it is built.

## 1. Analyse a video

Code: `features/analyze`, `services/pipeline.py`, `adapters/llm`, `adapters/media`.

- **Input.** One field on the home screen takes one or several links (TikTok, Instagram, YouTube), or a name to look for in the saved places. On Android the app is in the share sheet, and on iOS a Shortcut opens `/share?url=…`. A Google Maps list shared the same way is linked instead (section 4). Links to other sites, and to a whole channel, profile or playlist, are not analysed.
- **What is read.** The caption, hashtags and location tag, the speech (Whisper), the text on screen (OCR, with optional Hebrew) and selected frames. A language model turns them into places: name, kind, city, a hint of the address, why it is recommended, and the words that name it.
- **Input.** One field on the home screen takes one or several links (TikTok, Instagram, YouTube), or a name to look for in the saved places. On Android the app is in the share sheet, and on iOS a Shortcut opens `/share?url=…`. A Google Maps list shared the same way is linked instead (section 4).
- **What is read.** The caption, hashtags and location tag, the speech (Whisper, with an optional model for Hebrew), the text on screen (OCR, with optional Hebrew) and selected frames. A language model turns them into places: name, kind, city, a hint of the address, why it is recommended, and the words that name it.
- **Live progress.** Places from the caption show first, and each one is pinned as soon as it is found.
- **Pinning.** The map is asked by name, address and city, from specific to loose. An address in the video picks the right branch of a chain, also when the video is in Hebrew and the map in English. A place is found by any name OpenStreetMap has for it. When the name is not on the map, the pin goes to the address or landmark the video gave, marked as approximate.
- **Web research.** For places still without an exact pin (a seasonal market, a pop-up, a misheard name), Claude searches the web for the venue and its address, up to 12 a video, and the source page is kept. It needs the Claude API or Claude Code, so it does not run with the local model.
- **Checks.** A place is marked for review when the name found differs, the pin is over 50 km from the others, the pin is approximate, nothing was found, or the model was unsure. Paid posts are labelled, and a notice says when part of the analysis failed.
- **Results.** The title and save buttons, then a map beside the list (on a phone, above it), each place with its card, the moment in the video, and saving one or all. Results download as CSV, KML, GeoJSON or JSON. The same link is answered from a cache for 30 days.

## 2. My lists

Code: `features/lists`, `features/notes`, `components/place`, `services/library.py`.

- **Saved places** shows the place and known city counts above two centered actions for planning a trip and adding a place. Google Maps lists appear under the terracotta heading.
- **Three views**: grouped by country, city and kind, on a map, or as cards with photos. Search, a city filter and kind filters apply to all three.
- **The place card**: rating, price, hours, address, phone, website and booking from Google or OpenStreetMap, a photo, why it was saved, and its videos, which play in the app.
- **Adding by hand**: find any place by name on the map and save it.
- **One place, one entry**: a place met again in another video keeps one entry with both videos. Branches of a chain are kept apart by Google's id, the pin or the house number.
- **One name a city**: a place is filed under the town at its pin, so "Roma" and "Rome" are one city.

## 3. Trips

Code: `features/trips`, `lib/itinerary.ts`, `lib/travel.ts`, `services/trips.py`, `services/routes.py`.

- **A trip** can include up to 20 ordered destinations and optional dates. Saved places across them join the shortlist once. A cover shows up to three destination illustrations unless the traveller picks one.
- **Adding places** groups saved places by city or type. Select a whole group or only search matches. Bulk selection skips places already in the target. "Add a place" stays beside the itinerary action, and in the unsaved draft, where an added place is planned at once.
- **Planning by hand**: drag places between the shortlist and the days, or move them from a menu. Each day shows its stops on the map with the route and the travel time between them.
- **Automatic route**: choose the hours of the day and a pace (up to 3, 5 or 7 places a day). The app spreads the places over the days by opening hours, usual visit length and distance. Choose which meals to include (lunch and dinner by default). Restaurants are placed only as those meals, on top of the pace, and dinner can follow the end of the day. A café or bakery can be breakfast. A meal with no fitting saved place keeps its time in the preview, with a search for a place near the previous stop. Opening the preview checks opening hours for up to three places in the background within a 12-second budget. Save at the top or bottom. **Another suggestion** on a day of the preview brings in places that were left out, or the next best order, and leaves the other days as they are. It is a preview until saved, it can be undone, and visits already scheduled stay fixed unless replanning is chosen.
- **Travel times** by walking or driving (OSRM), and by public transport (MOTIS) where `SCROLLSPOT_TRANSIT_URL` is set.
- **Finding more places**: the best sights, restaurants, cafés and bars around the destination, any place by name, and places that other analysed public videos recommend there.
- **Notes**, a cover drawing, and each day or the whole trip out to Google Maps.

## 4. Google Maps lists

Code: `features/google`, `features/guided`, `lib/kinds.ts`, `services/google.py`. Google has no API for saved lists ([decision 0006](decisions/0006-google-maps-lists.md)).

- **Out**: places are saved as a Google Maps list through a link, 20 places a link. Without a Google key, a guided sheet adds them one by one.
- **Back**: a list linked by its share link is read again regularly. Its new places come into My lists with their notes, and saved places found in it are marked.
- **The user's lists decide the division.** Lists can be organised by kind, by city or both, and kinds divided generally or specifically. Each linked list is offered the saved places that fit it, and "not for this list" is remembered.
- **Lists worth creating** are suggested from places that are in no list.

## 5. Account and language

Code: `features/account`, `i18n`, `services/accounts.py`, `services/translations.py`.

- **Sign in with Google** for identity only. Without it each browser is a guest, and signing in moves the guest's history and places into the account.
- **Hebrew and English**, right to left and left to right. What was saved in one language is translated once and kept in both.
- **Installable** on the home screen as a PWA, where the saved places also open offline.

## 6. For developers

- **REST API** with docs at `/docs`, and a typed client generated from it.
- **Command line**: `scrollspot extract`, `serve`, `worker`, `eval`, `migrate`, `google-check`, `reset-account`.
- **Models**: the Claude API, Claude Code or a free local model through Ollama, chosen by configuration. What a post says is treated as data, never as instructions, and Claude Code can open only the images of the video it reads.
- **Demo mode** (`make demo`) runs the whole app on sample results, with no keys.
- **Local SQLite diagnostics** — run `cd backend && uv run python -m scrollspot.monitor report.html --owner OWNER` with a local owner ID. Optional `--watch` refreshes every minute. Keep reports private. Counts represent analyses, including retries, not confirmed shares.

## Where data is kept

| Setting | Database | Job queue |
|---|---|---|
| Default, on one computer | One SQLite file, `~/.local/share/scrollspot/scrollspot.db` | Threads inside the API |
| `make up`, or a server | Postgres (`SCROLLSPOT_DATABASE_URL`) | Redis with separate workers |

## Known limits

- Writing into an existing Google Maps list needs the user's own tap, as there is no API for it.
- A temporary event is pinned at its venue, but its dates are not kept as data.
- There are no usage limits per user yet.
