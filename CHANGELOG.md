# Changelog

All notable changes to this project. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Security
- Requests carry only what the app sends: an analysis or a translation is in Hebrew or English, and up to 500 places are saved at once. Clearing the shared results cache is refused where people sign in, because any guest could empty it for everyone. Other sites cannot show the app inside their pages. A place whose name starts like a formula is exported to CSV as text.
- A video cannot give the AI orders. Captions, comments, on-screen text and web pages are marked as data in every prompt, and Claude Code runs with only the tools each job needs: it opens the images of the video it reads and no other file, and web research has only the web. Before, an instruction hidden in a video could have had it read files on the machine that runs the app. The `claude-code` backend now needs Claude Code 2.1.248 or later (ADR 0013).
- A link sent to the server is opened only when it is on TikTok, Instagram or YouTube, by its exact domain. Any other address fails with a message, and a share link is followed only while it stays on its site. Before, the server requested any address it was given, including ones only it can reach, such as its own network. The command line still accepts files and other sites.
- Signing out removes the account's places, trips and history from the device, with the copy kept for opening offline. Before, the next person on the device could still see them when it was offline.

### Fixed
- With Docker Compose, `make down` and a new start no longer sign everyone out or cut guests off from their lists: the generated session key is kept in a volume. The key's file is private from the moment it is written.
- An analysis no longer waits forever when the job queue is down or the worker running it dies: it is shown as failed and can be tried again. The `scrollspot_jobs_in_progress` metric counts running jobs, and no longer only grows when workers are separate processes.
- The address in a Hebrew video picks the branch of a chain on a map that answers in English, and the other way round: streets are compared by sound, and house numbers must agree. Before, any branch in the city could be pinned ([decision 0003](docs/decisions/0003-verify-geocoding.md)).
- A place is found on OpenStreetMap by any of its names ("Spanish Steps" for "Scalinata di Trinità dei Monti"), and a different place whose main name is in another script is no longer taken for it.
- The branches of a chain named in one long video stay separate places, and so do Hebrew names that share a number ("כיכר 44", "בר 44"). A Hebrew name written without its geresh is the same name ("גירף", "ג'ירף"). Videos analysed before are read again.
- Hebrew text on the screen is read line by line, without the picture behind it: 78 of 100 test titles, where 12 were read before. It stays optional and its setup is now in the README. Videos analysed before are read again.
- The city filter and the menu that moves a stop to another day open in the app's own style in every browser. Safari showed its dark system menu. A thin terracotta edge marks the open menu in place of the thick outline, the list opens in the reading direction (to the left in Hebrew), and the outline for keyboard users is thinner across the app.
- An unknown address, a share without a video link and a page that breaks show a clear message in the app's language and a way on, inside the app's own frame. Before, an unknown address showed an unstyled English error.
- A trip that fails to load offers to try again. Before, a lost connection said the trip did not exist.
- Hebrew video rows show the count beside "מקומות" again, and long English titles are cut at their end.
- Places on the map are framed with room for their names, and the first stop of a day no longer hides under the day buttons.
- The trip calendar's buttons are no longer hidden behind the bottom bar of a phone.
- "Add a place" stays available once a trip has places, beside the itinerary action and in the unsaved itinerary draft. A place added from the draft is planned into it and its opening hours are checked.
- A place Google describes first as a steakhouse, or by its kitchen, is saved as a restaurant, not as a bar for the bar in it. Places already saved keep their category.
- Downgrading migration 0011 maps manual Statue of Liberty artwork to the previous skyline artwork and clears automatic Liberty selections so the earlier app can still read every trip.
- Places are pinned again where the map lookup had become too strict: a chain with several branches in the city, a venue OpenStreetMap holds twice, a city the map names in its own language ("Roma" for Rome), and an address the map writes in another script. The address in the video still picks the branch, and a branch the map does not know is pinned at its address, marked as approximate.
- Changes made at the same time are all kept. Notes or stops saved while the app chose a trip's cover, translated it or looked up its destination were overwritten, and so was "not for this list" chosen while the lists were being read. A list unlinked while it is read stays unlinked.
- A place already saved shows as saved when another video or list wrote its address differently, and is not saved a second time.
- A typed city matching saved places in a single country uses their location and translated city name. Ambiguous matches across countries no longer combine different cities on a single shortlist.
- Signing in keeps every place saved as a guest. A second branch of a chain the account already had was merged into the first one and lost, and the guest's trips then pointed at the wrong branch. A place saved in both now also takes the pin, address and Google id that the account's copy lacked. A branch saved again is found by where it is, also when the first one was removed since.
- Trips and destination suggestions distinguish cities with the same name in different countries, so Rome in Georgia does not pick up saved places from Rome in Italy.
- A YouTube video shared from a playlist downloads that video, not the whole playlist. Links to a whole channel, profile or playlist are refused.
- YouTube watch links retain their video ID in cache keys, so different videos cannot reuse each other's results.
- Google Maps list imports validate HTTPS service addresses before every request and redirect, rejecting unrelated hosts, credentials in URLs and custom ports.
- Sheets keep keyboard focus inside the topmost sheet, restore focus on close, and keep the page locked while nested sheets are open.
- Results explain when optional analysis stages failed, including results with no places, without displaying internal server errors.
- Saved places and trips show loading feedback and a retry action on initial request failures instead of a blank screen or an incorrect empty state.
- Sign-in invitations are hidden when Google sign-in is not configured.

### Added
- `scrollspot eval` measures whether each place was pinned at the right branch, not only named: labels can hold a verified pin and names in other scripts. Results come by language, with 95% intervals and the wrong pins that were not marked for review. Web research stays off unless `--research` is given, since it costs more.
- `SCROLLSPOT_HEBREW_WHISPER_MODEL`, an optional free model for Hebrew speech only. On 50 recordings ivrit.ai's Whisper got 23% of the words wrong, and `small` 53%.
- **Meals in an automatic route**: choose breakfast, lunch and dinner. Saved restaurants fill the chosen meals and don't count towards the pace, and those beyond them stay on the shortlist. Time is left for a meal with no place yet, with a search nearby.
- **"Another suggestion" on each day of an automatic route**: places left out come in first, then the next best order, and after the last one the first comes round again. Other days and visits already scheduled stay as they are, and nothing is saved until approved.
- Multi-destination trips, city and category bulk selection, illustrated trip cards and automatic opening-hour checks with save actions at both ends of the preview.
- A local per-owner SQLite report for repeated analyses and video mentions.
- **`docs/features.md`**, everything the app does today in one place, and a way of working for AI agents: each change is a pull request that the other agent reviews strictly, with suggestions for better and more efficient code, and again after every fix. `@claude review` in a pull request asks Claude for one (`.github/workflows/claude.yml`).
- **Instructions for AI agents** in `AGENTS.md`: the project's working rules, commands and layer rules, in one file that both Codex and Claude Code read (`CLAUDE.md` imports it).
- Automatic trip previews distribute saved stops over dated days using weekly opening windows, category-based visit durations, distances and estimated travel. Pick a daily time range and pace, look up missing hours on demand, review the map for each day, and save or undo. Existing appointments stay fixed unless replanning is selected. Migration 0009 adds nullable local visit times to trip stops. Manual reordering clears times on affected days and moving the start date clears outdated times.
- A single home field accepts video links or searches saved places. Recent videos and city shortcuts follow the main action. The original Playpen Sans wordmark, terracotta actions, cream backdrop and sand panels are restored. Map routes keep distinct colours for each day. Following a link to a new page now starts at the top while filters keep the scroll position.
- The library opens in grouped view. Place cards, city filters and map views share the same search state. Google Maps tools expand below the collection.
- Per-day walking and driving times use OSRM routes. Optional transit uses MOTIS v5 schedules at the local departure time, including waiting and walking. Configure SCROLLSPOT_TRANSIT_URL outside the demo. Migration 0010 stores incoming connections with visit times.
- **Every backend test runs on Postgres 18 too**, not only the storage tests: CI runs the whole suite a second time on a Postgres service, and `make test-pg` does the same on this machine, with `make db` starting Postgres 18 in Docker. A test database is emptied before each test, and only one whose name ends in `_test` (`scrollspot_test`, made beside the app's own on the volume's first start), so a mistyped URL can never empty a real database. The first step of moving the app onto Postgres, where it will run in every environment.
- **"Kinds of place in my lists: General / Specific"**, beside how lists are organised. Generally, pizzerias and sushi places are restaurants, in My lists and in the lists and places suggested; specifically, each kind apart. General by default: the level people name things at first (Rosch's basic level), the subordinate one being an expert's. A specific kind the user keeps a list of ("סושי") stands apart either way; nothing in Google Maps changes. Both questions are a statement in the user's words with an example under each choice ("General “Restaurants”", "Specific “Sushi”, “Pizzerias”"), as no choice should be vague; a shared `Choice` control. Preferences set one at a time keep the rest.
- **Finding a linked list by name**: past six lists, a field over them finds the lists whose title, in either language, holds what is typed ("איטל" and "ital" both find "מסעדות איטלקיות"), folded or not.
- **A kind the user keeps a Google Maps list of shows that list** in its section of My lists: "Linked to the list “גלידה” in Google Maps" (it opens it), how many of the kind's places there are in it, and the ones missing a tap from going into it. Not a new list to save: the user has theirs.
- **Every saved place shows its whole card in My lists, always**, as Google Maps shows a place: rating, price, the hours (today's and the week's), address, phone, website, booking a table, why it was saved and where from, Google Maps and directions, and its tools (in Google Maps, remove). Nothing to open. A card asks Google for its details only once it is seen, and only when what was kept of them is three days old: shown always, cards would otherwise ask for every place, when Google's terms allow no fetching ahead and the key's quota is small. The phone, website and booking are now kept with the rating and hours for that.
- **A quiet dot by a place's name where its Google Maps list has no note for it**: a tap, or the mouse over it, says "No note on this place in the list “Cafés” in Google Maps". A toggletip, as the accessibility guides advise over a tooltip (a touch screen has no hover): its own small button, open on a tap or under the mouse, closed by Escape or a tap elsewhere, kept inside the screen, and said by a screen reader as it opens.
- **Each place says which of the user's lists it is in**, by their emoji and titles, under its name.
- **"Not for this list"** on each place a list's sheet offers it: never offered for it again (`POST /api/google/lists/{id}/decline`). And a place already in one of the user's lists is offered for no other: one kept in "מסעדות איטלקיות" is not mixed into "מסעדות".
- **A place Google knows by no name goes into a Google Maps list by its address** (a Hanukkah fair at a café's address), where it said "not found in Google Maps". The address goes as an address reads: without notes in brackets and parts said twice ("זרחין 13 (ליד Augie's), רעננה, זרחין 13"), and with its city and country where it is only a street.
- **List titles in the reader's language**: each list's title is put in the other language once by the fast model ("מסעדות איטלקיות": "Italian restaurants"), so My lists in English names its kinds, lists and origins in English (a kind's list goes by the kind's own name).
- **A place's summary copies as it reads**: why it was saved, then "Saved from the video: vt.tiktok.com/…" and "Saved from the list “…” in Google Maps", lines of words with the link only on the link, and no "Watch the video" button among them. A list's sheet shows it under each place it offers, outside the button that opens the place, to copy into the note in Google Maps.

### Changed
- One typeface across the app. In English, about half the headings were handwritten (Playpen Sans) beside plain ones on the same screen; all are Assistant now, as Hebrew headings already were. English visitors download about 190 KB less.
- On a phone, a video's results open with what was found and the buttons to save it. The map and the list follow. Before, the map filled the first screen.
- Empty days of a trip take one line each on a phone and on a computer, so a new four-day trip no longer needs a long scroll past four large boxes.
- A city with up to four saved places opens with all of them showing, without opening each kind first.
- Place kinds are written in the app's brown. Orange, pink, purple and turquoise labels were off brand and hard to read on cream. A place without a photo shows its kind's emoji.
- The latest videos show each video once, by its newest search.
- Explanations and the Google Maps tools open from the same chevron as every other section, and links inside the app no longer carry the diagonal arrow that means "opens another site".
- Each page names its browser tab.
- The app opens faster: the map's code, more than half of the whole, is fetched the first time a screen shows a map, and scripts, styles and fonts are kept by the browser until they change. The first script went from 538 kB to 236 kB compressed.
- Walking and driving times between two places are kept while the server runs, so planning a day again, in another order or for another person, no longer waits for the free router's one request a second.
- The pace of an automatic route no longer means 3, 5 or 7 places. It is a share of the day's free time, so a longer day or shorter visits hold more places, and a full day takes as many as sensibly fit. A saved day that is fuller than the pace keeps its places and gets no more.
- The Google Maps lists heading uses the terracotta accent. A compact library header shows place and city counts above two centered, equal-width actions. Search keeps the navigation in place. Library cards reserve consistent photo space and older trips can recover a missing flag from unambiguous stops.
- Opening the preview replaces the manual hours button with a bounded background check.
- **How the lists are divided moved off the top of "My lists in Google Maps"** into a sheet behind a quiet chip beside the lists ("By kind · general kinds"), and is asked once by itself when the first list is linked, the moment it starts to matter. A choice made once and rarely changed stays near what it shapes without standing above the lists, as Apple's and Android's guidelines advise for settings; the chip says what is chosen now.
- **Linked lists with places that fit them come first**, then the rest, each in the alphabet's order: what there is to do is in view without unfolding all the lists.
- **Migrations are checked before they run**: Squawk reads the SQL each new migration runs on Postgres (`make lint-migrations`, part of `make lint` and CI). On Postgres a migration waits at most 5 seconds for a lock and runs at most 5 minutes, so one that would hold every request behind it fails instead. `alembic upgrade <from>:<to> --sql` writes a migration out as SQL.
- **Real tables for what people keep** ([decision 0012](docs/decisions/0012-real-tables.md)): saved places, trips, linked lists and preferences were each one JSON document; now each fact is a column and each list a table of its own (a place's sources, its words in each language, its notes in lists; a trip's stops; a list's places, titles and verdicts), with keys, named constraints (a pin has both coordinates or neither, a trip's dates are both there and in order) and `timestamptz` times. An `owners` table holds whoever keeps data (the local user, a guest, an account), and deleting one deletes all of theirs. Migration 0008 moves every document over in one transaction, reading every shape the app ever wrote; on a copy of the real database every place, trip, list, preference and user came back equal. Before a migration runs on a SQLite file, the file is copied aside as `<file>.before-<revision>`.
- **The backend's layers are checked, not only agreed on**: import-linter runs in `make lint` and CI, so services never import adapters, the API reaches them only through the composition root, and the domain imports nothing else ([decision 0009](docs/decisions/0009-layered-architecture.md)). What the services borrowed from adapters moved into the domain: the LLM interfaces, `NameResolver`, `PipelineStages` (the real stages in `adapters/stages.py`, built by `bootstrap.make_pipeline`), the Google Maps URL builders, and the errors services raise. Choosing the LLM backend moved to `adapters/llm/backends.py`.
- **Docker Compose runs Postgres 18**, its data on a new volume mounted at `/var/lib/postgresql` (where 18 keeps it), and reachable from this machine only, on `127.0.0.1:5432`.
- **In the alphabet's order**: the linked lists, the countries, the cities, the kinds of place and the places in each (א-ב in Hebrew, A-Z in English; "Other" and the unknown last). The kind chips stay the biggest few, in the alphabet's order too. Lists worth starting stay the biggest first.
- **Explanations behind an (i), as the best apps keep theirs**: the screen says what is there and what to do, and why or how it works is a tap away, or under the mouse, by what it explains. The panel of Google Maps lists, how lists are organised, the lists worth starting, the places that fit a list, the kinds of place, what Google Maps gives each place saved, and the Google map with icons. The (i) and not a (?), which people read as help and support (Nielsen Norman Group); and steps a task needs stay on the screen, as nothing it needs should hide in a tip.
- **The sync status sits with the linked lists**, beside how many are linked and linking one more, not by the panel's title.
- **My lists is divided by the user's own Google Maps lists, the truest division there is.** A list that is a kind as a whole ("גלידה", "מאפים") gives the kind its name and emoji, in the sections, the chips and the search ("גלידה" 🍦, not "Gelato shops"). A list that is a kind of its own within one ("יוגורט", "מסעדות איטלקיות", "סופרים") is a section of its own, right after its kind, holding the places saved from it. A place saved before it was in a list keeps where it was. Lists worth starting leave out the places a list of the user's already holds. The server says what each list is to the division (`section`).
- **The fast model judges which saved places belong in each list**, as its keeper would: the places a list's kind and area offer it are put to the model with the list's name and places, and only those it says belong are offered (a supermarket list takes no Christmas market). Each verdict is kept with the list and asked once; a place not judged yet isn't offered; changing how lists are organised judges the new ones at once.
- **The fast model knows what each kind of place is** ("a supermarket is a shop, not a market; a Christmas fair is a market").
- **The fast model reads what each list is for**, from its title, emoji and places, once per title (renamed, it is read again): its kind ("מעדניות" 🧀: shops), and whether it is a kind of its own within it ("סופרים" of shops, "יוגורט" of gelato) or the kind as a whole ("חנויות"). Until it has, a title that is a kind's name is the kind ("מאפים"), and one with a kind's word in it, or a sort of a kind ("יוגורט", "סופרים"), a kind of its own. The app and the server share one answer for a list's kind (`kind`, `kind_from`): "מאפים" is the bakery list, so "Bakeries" is no longer offered to start beside it, and it is offered the bakeries saved.
- **Many linked lists don't all show**: six, those with something to do first (places not in My lists yet, saved places that fit, nothing read from it), and "Show all 14 lists" for the rest, folding back with "Show fewer lists". Linking one more is above them, beside how many are linked, and opens there; it was a tile after the few shown, with the rest folded below it. With none linked yet, the big tile invites the first.
- **Linking a list says what it is doing**: "Linking the list and adding its places to My lists. A long list can take a minute."
- **A saved place shows its details at a glance, always, as a Google Maps list does**: under its name, its rating and price, whether it is open now, and today's hours. A place whose details were never seen, or not for three days, asks for them as it comes into view (not before: Google's terms allow no fetching ahead), and they are kept for next time. Its name, or that line, opens its whole card in its place (photo, the week's hours, address, phone, website, booking).
- **Sushi is a kind of its own: "Sushi restaurants" (״מסעדות סושי״, 🍣)**, from a place's name ("Zuma בר סושי", "Matsuri Sushi Bar") or its list ("סושי"), and from Google's "sushi_restaurant". A restaurant in a list of pizzerias or of sushi becomes one, and a restaurant whose name says pizzeria or sushi is one, put right on the next sync.
- **A place's card stands whole from the first frame, as in Google Maps**: what is known shows at once (a saved place keeps the rating, price and hours from the last time its card opened), what is on its way holds its place in its size (no "loading…" line), the photo fades in over the kind's emoji, and a card opened again in the session shows everything at once. The map's details no longer wait for Wikipedia: what a place is comes apart (`GET /api/places/about`) and fills its place when it comes.
- **A linked list's sheet opens on what to act on**: the saved places that fit it first, and the list itself folded.
- **On a computer, the link to open on the phone**: "Copy the link, to open on your phone" in the ready sheet copies the link itself, which the Google Maps app opens. The address the computer's browser shows once the list is open is no link for the phone: Google turns the link into a page the app for iPhone refuses.
- **How the user's Google Maps lists are organised is theirs to choose, any time: by kind of place ("Restaurants"), by city ("Rome"), or both ("Restaurants in Rome")**, kept with the account (a guest's choice comes along on signing in, unless the account has its own). The lists suggested to start follow it, and so do the places offered for each list: by kind, its kind from every city; by city, what is near its places (of its kind, if it is a list of one); by both, its kind near its places.
- **Every saved place says where it was saved from**: "Saved from a video" (its link, and watching it), "Saved from the list “…” in Google Maps" (opening the list), or "Saved in ScrollSpot" for a place found on the map or added by hand.
- **Each kind of place in a city can be saved as a Google Maps list of its own** (a city of one kind has the city's button alone).
- **A place added by hand is shown where it went.** Closing the sheet clears a filter or search that hides it, opens its city, scrolls to it and lights it for a moment. Found places load 20 at a time as the list is scrolled to its end (up to 60, Google's limit), and the field says what it takes: a place's name, a city, or a kind of place in a city ("Pantheon in Rome", "cafés in Rome").
- **Removing a place asks first**: the trash asks "Remove?" and only a second tap removes it.
- **A saved place shows its full explanation, and the video it came from** with "Watch the video" beside it (by what it plays, as the proximity principle has it).
- **The extra categories are in the alphabet's order** in the "more" menu.
- **One search field** (with its button inside: the app's green once there is something to look for, a quiet grey before) for adding a place and for a trip's map.

### Removed
- **"Google map with icons"** (a file for Google My Maps), in My lists and in a trip's plan, with what made it.
- **The at-a-glance line under a saved place's name** (rating, open now, today's hours, opening the card): the whole card is there.
- **Notes as a feature of their own**: writing or changing a place's note in the app, the marks and the comparison where a linked list's note differs, "Copy summary for Google Maps" (in rows, cards, the guided adding and a video's results) and the hints to paste notes in Google Maps. They weighed the app down. A place still shows why it was saved (a list's note comes in with it, and follows the list) and where it was saved from.

### Fixed
- **A saved place's card shows its Google details in English too**: a place saved without a Google ID ("גלידת נווה צדק, נמל ת״א") is looked up in the language of its own name, then its details are fetched in the reader's; looked up in English, Google answered with English names that could not be matched to the Hebrew one, and the card showed only the name and address.
- **The Vatican is counted in Rome**: a place there (the Vatican Museums) is in Rome, Italy, as a traveller counts it, not a country of its own with "Rome" inside; places saved so before are moved on the next sync. Its address stays as the map has it.
- **Supermarkets are shops, not markets**, by their names ("Supermercato", "סופר", "מכולת") and their lists ("סופרים").
- **A list being linked no longer shows as "0 in My lists, not in My lists yet"** while its places come in: it is kept once they are in (an empty one too).
- **Places from a list come in faster**: a town's name in Hebrew is asked once a town, not once a place (a list of 41 places in Rome asked OpenStreetMap, one question a second, for each).
- **A place closed all day says "Closed today"**, once, not "Closed now · Closed".
- **A place saved from a list takes the list's kind, as the user filed it**: a hotel saved from "בתי קפה" for its breakfast is a café, and one from "ברים" a bar, whatever their names say. A place whose note in the list linked a video took the video as its source and lost the list: the list is now kept among its sources, and places saved so before are found by the video in the list's note. A place keeps its own kind where that is one of the list's or a closer kind of it (a pizzeria in "מסעדות", a museum in "אטרקציות"), takes a list's that says more of it (a restaurant in "פיצריות"), and keeps it if it was saved before it went into the list. Never from words in its note: "בר ושני המליצו" (two friends) made a pizzeria a bar. Places categorised otherwise before are put right on the next sync.
- **A place saved from a list whose note links a video says both**: "Saved from a video" and "Saved from the list “…”", where only the video showed.
- **More list titles name their kind**: "מאפים", "בייגלים", "אטרקציות", "מעדניות", and English ones in the plural ("Bakeries", "Cafés", "Beaches"), besides the Hebrew plurals and both spellings ("פיצריות", "פיצרייה", "גלידריות").
- **The top of a sheet's body is no longer cut**: its outline (the list's "Open the list" button) was clipped by the scrolling body.
- **On an iPhone, "Open in Google Maps" opens the Google Maps app itself** (by the app's scheme for Google Maps links), not Safari first: there, Google turned the list into a page whose "open in the app" the app refused. "No Google Maps app? Open in the browser" keeps the link for a phone without it.
- **Hebrew text quotes as Hebrew does, with ״…״**, in place of „…” and straight quotes (״מסעדות״, ״שמירה״); a test keeps every Hebrew string so.
- **Saved places show at once everywhere.** A saved place joins the lists from the server's answer, and every view of saved places (the Google lists' counts, trips, found places' "saved") is fetched again after a save, a removal or a list's change; before, only the lists were. The offline copy of the places answers only offline: its 4-second timeout served the list from before a save whenever the server was slow right after it.
- **A removed place leaves its trips.** Its stops stayed, and the trip counted places it no longer showed; upkeep clears such stops left from before, also for those with no places left.
- **Places with a wrong pin are found in Google by their name in town.** "כיכר 44" was pinned by OpenStreetMap at a square 1.5 km away; not found near the pin, a place is looked for in its town by its very name, and found, takes Google's pin and address.
- **Hebrew names are compared word by word.** Name matching kept Latin letters only, so a Hebrew name was its numbers; generic words ("כיכר", "מסעדת") don't count, and a name only a number tells apart needs that number.
- **The search field's frame is no longer cut off** in a sheet (drawn inside the field), and its button shows once there is something to look for.
- **A place from a Google Maps list no longer offers "Watch the video"** for the list's link, nor puts that link in its summary: the list is where it came from, not a video.
- **Add a place by hand.** "Add a place" on My lists (and in its empty state) opens a search on the map: type a name, best with its city, and save it with a tap, with the map's city, address and kind. Typing a name in the top bar offers "Add "<name>" to My lists", which opens it already looked for. Looked up on Enter or "Find", not on every letter, to spare the map key's quota.
- **How to link a list, said where it is linked.** The link form has "Where do I find the link?" (open, when you came to link one): open the list in Google Maps, Share (anyone with the link can view), paste it here. After linking, it says how many places came into My lists. The Google lists panel now says that linking brings a list's places, and later additions, into My lists.
- **"Fewer suggestions"** folds the lists worth starting back to three.

### Fixed
- **A sheet no longer pulls focus off the field in it.** It took focus on opening and again whenever its opener re-rendered, so a field set to take focus (or one being typed in) lost it.
- **A new version of the app loads by itself.** The offline copy checks for one on opening, on coming back to the tab and every hour, and reloads the page when it takes over; before, the browser kept the old version until reloaded by hand, more than once.
- **"Save anyway" is quiet.** In the popup, the advised choice is the full button (only the new places; or closing, when all are in Google Maps already) and saving all of them anyway a text button, as Material Design and Apple's guidelines advise for less likely actions. Buttons have a `quiet` style for such actions.
- **My lists scrolls as one page** on a wide screen: the Google Maps lists beside it no longer scroll on their own.
- **Save a whole kind of place as a Google Maps list.** On My lists, picking a kind (restaurants, say) opens a band over its places: the kind, how many from all your lists and how many are in Google Maps, and the city's own save button for all of them. Before one is picked, a line says it can be. A save button whose places are all in Google Maps already steps back to the quiet style, on cities too.
- **Saving as a Google Maps list asks first when some places are already there.** When some of the places (a city's, a kind's, a video's) are already in your linked Google Maps lists, a popup asks: only the new ones, or all? When all are there, it asks whether to save them anyway. A trip's or a day's list holds them all, and adding into a list counts only what that list lacks.
- **What a saved place brings, said where lists are.** Places saved from here are Google's own in Google Maps (photos, opening hours, rating, directions); the ready sheet and the Google lists panel say so. Google takes no note from a link, so a linked list's places without a note in Google Maps get "copy note" in their row.
- **Saving a list in Google Maps, step by step, and why to link it.** The ready sheet says how: open the places, select them all and tap Save, pick your list or make a new one (into a linked list, it names that one). Linking a list is offered for what it brings: more of your saved places that fit it, and what's in it marked here. "Lists worth starting" shows the biggest three, the rest behind "more suggestions".
- **List links open in Google Maps on iPhone.** They are built as Google Maps' own Save button builds them: on maps.google.com, the ids joined by bare commas. The www.google.com form (the one Google's lookup returns) got "link not supported" from the Google Maps app for iPhone. Places added one by one open exactly by Google's id when it has one.
- **Google Maps lists hold the places asked for, in as few links as fit.** Google's name lookup is taken only when it is sure (HIGH): unsure, it gives what holds the name (Rome for "Alice Pizza, Rome"), which made four places one and a list of 20 open with 17. The others are searched for by name around their pins, and a guess kept from an earlier save is dropped. The requests' places make as few links as hold them, whatever country each is in (Google Maps shows 20 per link and says it can't load the rest); each part says how many places Google will show, and the sheet says to add the next parts to the same list.
- **Works with a free Maps Demo Key.** Its daily limit, once reached, rests Google until later as a refused key does (OpenStreetMap stands in), and saving a list falls back to the link that needs no key instead of failing. Upkeep asks Google for ratings and hours only for places on trips, where they are shown, so it doesn't spend the day's requests.
- **Add new places to a Google list you already have, at once.** A linked list's "Would fit this list" opens all its fitting places in Google Maps through one save link, and says to pick that list (not a new one) after "Select all" and "Save"; the live sync then shows them in the list.
- **Choose a trip's drawing by hand.** "Change drawing" on a trip's cover opens every drawing (named in both languages) and "Automatic"; a drawing chosen by hand stays through new dates and upkeep, and Automatic gives the choice back (`PATCH /api/trips/{id}` with `cover`).
- A place in a linked list's sheet (in the list, or fitting it) opens in place as its card: what it is, hours, rating, its videos, Google Maps, and its note to copy into the Google list.
- "Lists worth starting" offers a Google Maps list for every kind of saved place without one, from a single place (hotels too), not only kinds with three.
- Without a Google key on the server, "Save in Google Maps" still works: places Google already knows by id open as a list through Google's shortlist link, built here (up to 20 a link, no key needed), and the rest are added one by one (the guided walk through Google Maps). Every "lists worth starting" card has its button.
- **A place's card says what it is and which videos recommend it**, as Wanderlog leads with a description: Google's summary, or Wikipedia's (the article OpenStreetMap links the place to, or one at its pin named like it), in the reader's language (translated when Wikipedia has no article in it, never shown in another language), with its picture when the map has none and a link to read on. Under the details, "Recommended in 3 videos" opens the videos from the shared catalog that name the place, each to watch at its moment (`SCROLLSPOT_WIKIPEDIA`).
- "Where to?" shows each town's region beside its country, and keeps towns of one name apart (Cervino in Campania is not Breuil-Cervinia under the Matterhorn). A trip's season cover is chosen knowing the destination's region and point, and a destination typed by hand is asked about too.
- **"Recommended in videos" on a trip's map.** Where videos analysed with the app recommend places near the destination, the trip's ideas open with them: numbered on the map, most recommended first, each card with what its video says and the video to watch; added to the trip, a place keeps its why and its video.
- **A Google map with icons, for a city or a trip.** "Google map with icons" downloads a map for Google My Maps: each place with its kind's emoji before its name and in its kind's colour (a trip's, in its day's colour), and inside it why it was saved, its address, video and Google Maps link; columns for the kind and the day to group by. Importing it in My Maps takes three clicks (the app says how), and the map then shows in the Google Maps app with the saved places. Pins use My Maps' own pin styles, so they import as its own.
- **Covers for a season, only where it decides the trip.** A specific place visited almost only for one thing at that time of year gets that drawing (Cervinia in December skiing, a beach resort in summer the beach, a wine village at harvest the grapes); countries and cities keep their own drawing whatever the season (Japan is Fuji, not skis). The fast model is asked once per place and dates, and again when they change; covers chosen by the first rule are chosen again in the background. New drawings: skiing, the beach, grapes.
- **A shared catalog of places videos recommend.** Every finished analysis files its places (those found surely, at their own pin) with the video, its author, why and the moment, one entry a place whichever map found it; analyses from before are filed once. `GET /api/places/recommended` gives those near a point, most videos first, each told by a video in the reader's language. Only public videos come in, never a user's lists or notes.
- **Google's rating and the day's hours beside each stop**, as in Wanderlog: ★ 4.6 (5,210), the price, and the place's openings on that day of the week, or "Closed that day". They are kept on the saved place when its card opens and filled in the background for places Google knows by id (refreshed monthly); OpenStreetMap's hours stand in without a rating while Google doesn't answer, and never replace Google's.
- A place planned twice (two days, or a day and the shortlist) is one pin on the trip's map, numbered for the day in focus, the stop picked, or else its earliest day.
- **Explore on the map, with a card before adding.** A trip's ideas (sights, restaurants, cafés, bars) and searches by name open as numbered pins on the map with "1 of 20" arrows. Each place's card shows its photo, rating and number of reviews, price, open now with today's hours and the whole week, address, phone, website and table booking; a place already in My lists shows its video and quote too. "Add to trip" adds it to the day it was looked for from, or any other. With Google, ideas are Google's most popular places of the kind; with OpenStreetMap, its best-known ones, labelled as such. The same card opens from every map: My lists, trips and video results (`/api/places/nearby`, `/api/places/details`, `/api/places/{id}/details`).
- **A day's route on the map.** Tapping a day (its chip in the header, or "Show this day on the map") frames its stops, fades the rest and draws the walk or drive between them in the day's colour (`POST /api/routes`, OSRM; straight dashed lines when routing is down).
- **Trip covers drawn for the destination:** one flat icon on a bold ground, like a travel book (the Colosseum for Rome, lemons for Italy, Fuji for Japan, and twenty more), the sun over hills anywhere else. A destination typed by hand gets its country, for its cover and flag.
- **Google Maps lists, managed and live.** Linked lists are cards with their icon, how many places, how many are in My lists, and what would fit them; they are read again every few minutes while the app is open. New places in a list come into My lists by themselves, with the note saved in the list as why, a category from the place's name or the list's title, and the country; a place removed from My lists stays removed. Each list opens to see its places, save the missing ones, add fitting saved places through Google Maps, open or unlink it. A list Google shows as empty says how to share it.
- **A place is in the town at its pin.** Saved places are named after the city the map puts their pin in (anywhere inside Rome is Rome, even where the map marks an old village), or outside cities after the village or town (Breuil-Cervinia, not the municipality Valtournenche a caption or an address gives), in English, so a town is one list whatever its places came from. Places saved before are renamed a few at a time as My lists opens.
- **Every town is named in every language as it is saved.** The map names the town at a place's pin in each language (Ra'anana / רעננה); a town the map has no Hebrew name for is transliterated by the fast model in the same step. When the app starts, everything saved before is brought up to date in the background (`SCROLLSPOT_UPKEEP_ON_START`).
- City maps in My lists start closed.
- A town named from a pin gets its Hebrew name from the map's records at once; a city group reads in the reader's language as soon as any of its places has the name (one untranslated place no longer turns "רומא" into "Rome").
- Translations run again whenever places are added or a town is renamed, not only when the app opens or the language changes, so a new town is named in Hebrew without reloading.
- My lists sit beside the Google Maps lists on wide screens (the countries on the reading side); on a phone the Google lists come right after the header.
- "Lists worth starting": kinds of saved places with no Google Maps list yet (three restaurants or more, say) are offered as a list to create in Google Maps, to link back here. A linked list's kind is read from its title or from most of its places.
- "Where to?" offers every country (named by the browser in the app's language) and any city or town in the world (OpenStreetMap, `GET /api/places/destinations`), after the places with saved places. Every country has a cover: its own drawing, or that of a place like it (Norway's fjords are Switzerland's peaks); big cities have their own.
- Cities are named in each language from OpenStreetMap's own records first ("Barcelona" is "ברצלונה"), the same every time and with no model; the model translates only what the map doesn't name. Trip destinations too.
- The top bar's search finds places and cities by their names in every language, and one city saved as "Roma" and "Rome" is one city everywhere (search, destinations, lists).
- Tapping a stop's pin shows its whole day: the day's stops framed and its route drawn, like tapping the day.
- A video link in a Google list's note ("ספר בעיצוב אישי https://www.instagram.com/reel/...") becomes the place's video, watched in the app; the rest of the note is why it was saved. Places imported before are fixed on the next sync.
- Places no word categorises ("Bao Bao - Ravioleria") are categorised by the fast model from their name, note and list; a list's title ("Gelato in Rome") is a hint, not the answer.
- A linked list opens grouped by country and city, and the saved places that would fit it come with a link each that opens the place in Google Maps, to save it to the list there.
- "Add a place" groups saved places by category.
- `scrollspot google-check` checks the Places API (New) too: what a place's card gets (rating, open now, hours, description, photo, phone), or Google's reason for refusing.
- Hebrew searches that OpenStreetMap can't match ("הותיקן") are searched again in English; found places carry Google's exact id (Maps Tools), so "Google Maps" opens that one place.

### Changed
- **Everything saved follows the language, by one rule.** Each place keeps its name, why, city and address per language (`localized`, replacing `translations` and `names`; older places are read as before), and the translation pass fills what is missing: Hebrew names and addresses in English, cities named by a map ("Roma") in both languages, trip destinations ("רומא" / "Rome"), search summaries. Cities are grouped by their English name, so "Roma" and "Rome" are one list.
- A lint rule (`scrollspot/no-literal-text`) fails on interface text written in a component; the strings are one file per language.
- Categories are one list on the server (adding `street_food` and `dessert`, retiring `pastry`), typed through the API, so the interface can't miss a name, emoji or colour. Category chips start with cafés, restaurants, bars and markets, then the rest by size, "Other" last.
- An empty day says so, with an "Add a place" button; dragging into it is a hint below.
- The top bar is the same width on every page, trips included.
- Day chips read "Wed 16" in English.
- Code: map services are one package (`adapters/maps`: Google Places, Nominatim, Maps Tools, shared lists, routes) behind a `Geocoder` port; repositories are a module per aggregate; the trip page is split into planner, map, exploration and drag; place helpers are split into localisation, grouping and Maps links.

### Fixed
- Google ids from a list page that are not Place IDs ('/g/…', '0x…:0x…') are no longer kept as a place's Google id: Google's shortlist link opened them as "place not found". Places saved before are cleared at start, and the save link takes Place IDs only; the rest are added one by one.
- **Photo posts are read whole.** An Instagram carousel brings every photo (each slide's largest picture; its videos as videos), a photo-only post its photo, and a TikTok photo post every slide (from the post's own page, through yt-dlp's TikTok extractor) instead of the cover alone. A carousel's photos are read beside its videos.
- A place's row shows only "Watch the video", without "From:" and the link.
- Sheets scroll inside themselves under their title (a long linked list's places and suggestions could not be scrolled), and are drawn outside the column that opens them, so the page behind no longer shows through.
- A Google key refused once (before an API was enabled) rests Google for ten minutes instead of until the server restarts.
- A second branch of a chain in the same city (another Zara) is saved as its own place instead of merging into the first, so importing a list no longer leaves it "missing".
- Shared lists whose places sit elsewhere in Google's answer are read (places are found by their shape).
- OpenStreetMap results showed the place's name again at the start of a long address; they show street and city now.
- The picker's title said "Add from my lists" on the search tab.
- "Where to?" listed a city several times (OpenStreetMap also returns its district and administrative area): one per name and country now, the most prominent, with the country named beside it.
- A city analysed in English ("Barcelona") stays English in Hebrew no more: a city is named in Hebrew only by a Hebrew name, and translated otherwise.
- Google place details asked for fields in a way Google may refuse (a sub-field of the opening hours, a newer place type), which silently fell back to OpenStreetMap; they ask for plain fields now, and Google's reason for any refusal is logged. Descriptions fall back to Google's AI overview where there is no editorial one.

### Added
- **Everything follows the app's language.** Switching to English (or back) translates, once and with the fast model, every saved place's "why", Hebrew place names (כיכר הבימה: Habima Square) and the summaries of recent searches; the originals are kept (`POST /api/translate`, migration 0005 for job summaries). Trips are named after their destination in the current language ("Trip to Rome" / "טיול לרומא") unless renamed, and the base map's own labels switch language too.
- **Trips like Wanderlog's:** a range calendar (two months side by side, start and end in two taps) for the dates; "Find a new place" beside "From my lists", which searches the map near the destination (Google Places or OpenStreetMap, `GET /api/places/search`) and adds any place in a tap; "Ideas for places" cards (things to see, restaurants, cafés, bars at the destination); the map opens on the destination before any place is added; each day has "Today's route in Google Maps" (its stops in order, walking or driving) next to saving the day as a list.
- My lists: category chips in the plural, the biggest five first and the rest under "more categories"; searching a category's name ("markets", "שווקים") filters by it and lights its chip.
- **Watch the video in the app.** Every result and every saved place's "Shows at 0:08 in the video" opens the post in a player sheet (Instagram, TikTok and YouTube embeds), with a link to the original. YouTube starts at that second; Instagram and TikTok embeds can't seek, so the sheet says which second to look at.

### Changed
- The mark: a light sage spiral around a deep sage map pin with a hole, no pink.
- An event or pop-up found by web research opens Google Maps at its address, not at a search for its name (Google has no place called "Hanukkah fair"), and directions go to the address too.
- Places imported from a Google list take the city name the lists already use nearby ("Rome", not "Roma").
- Addresses are tidied before they go to Google Maps or on screen: notes in brackets ("near Augie's") and repeated parts are dropped, so "זרחין 13 (ליד Augie's), אזור התעשייה, רעננה, זרחין 13, רעננה, ישראל" becomes "זרחין 13, אזור התעשייה, רעננה, ישראל". Results already cached are tidied too.
- The timestamp under a place reads "Shows at 0:08 in the video" instead of a bare "0:08".

### Removed
- Importing saved places from a Google Takeout file. Uploading an export is too much to ask; linked share links cover it without files.

### Added
- **Google Maps is where the places go.** "Save as a Google Maps list" on every city, trip, day and video result: Google's Maps Tools Resolution API finds the places (free, up to 20 per call, one batch per country so Google knows the region) and returns a link that opens them as a list to save in Google Maps. Google's place id is stored on each place, so "Open in Google Maps" and directions land on exactly it. A video's places are saved to the lists first, in the same tap.
- **Linked Google Maps lists mark what's added, by themselves.** Link a list by pasting its share link, or by sharing it from Google Maps to ScrollSpot (the share target recognises Google Maps links). Every saved place found in a linked list is marked as in Google Maps (by Google's id, or by a similar name within 250 m), and opening My lists reads linked lists again when the last read is over five minutes old, so places added in Google Maps later get marked too. Places only in Google can be added to My lists in one tap. Shared lists are read the way the list page reads them (Google has no lists API), behind one adapter that fails softly.
- **Evidence for each place.** The extraction now returns the words in the post that name the place (a line of the caption, the speech or the on-screen text), shown in quotes under it, with the second in the video where it appears (a deep link on YouTube). Posts marked as paid or gifted (#ad, paid partnership, שת"פ, בשיתוף עם, a discount code) get a "Sponsored" tag.
- `scrollspot google-check`: looks three places up with the server's key and prints the save-to-Google-Maps link, to confirm the setup in one command.
- Backend: `google_lists` table (migration 0004), `GoogleService`, `/api/google` endpoints (save, link, sync, import, unlink); `SavedPlace.google_place_id` and `quote`; `Post.sponsored`; `/api/health` reports `google_maps`.

### Changed
- With a Google key, OpenStreetMap stands in for Google Places when Google refuses the key (for example when only the free Maps Tools API is enabled) or can't be reached, instead of leaving places unpinned.

### Added
- **My trips**, a trip planner in the spirit of Wanderlog. Pick a destination (the field suggests the cities and countries you have saved places in) and optional dates; the new trip opens with every saved place there on its "Places to visit" shortlist. The plan page has the list on one side and the map on the other: notes that save as you type, the shortlist, and one section per day with its own colour. Stops drag within a day and between days (mouse, touch or keyboard), or move with a menu; each day shows the rough walking or driving time to the next stop with a link to the real directions. Pins on the map carry the stop's number in its day's colour; tapping a row flies the map to it. On phones the map is a full screen behind a "Map" button.
- Backend: `trips` table (migration 0003), `TripService`, and `/api/trips` endpoints to create, rename, date, fill, arrange and delete trips. A guest's trips move into the account on sign-in, like their places.
- The top bar's field works from every screen: paste a video link to find its places, or type a place, city or country to find it in your lists (with counts, keyboard navigation and a combobox for screen readers).
- My lists has its own search field and opens filtered from the top bar (`/lists?q=`).

### Changed
- My lists is grouped by country first (big, with its flag), then by city, then by category. Every level folds.
- A new mark: a sage spiral (the feed you scroll) winding onto a hibiscus pin (the place it lands on), on no ground of its own. It stands to the right of the name in the top bar, in both languages, and the home page no longer repeats it above the headline. Home-screen icons put it on the app's canvas colour, with a full-bleed maskable icon.
- The top bar is laid out like Wanderlog's: mark and name (home), tabs as pills with the lists count, the search field, language and account.

### Fixed
- A cafe, restaurant, bar, shop or hotel is never pinned on a street, square or district. OpenStreetMap answered the cafe "כיכר 44" with Hostages Square ("כיכר" means square), and a Hebrew name can't be compared with the English one it returns; such hits are now rejected, so web research pins the place by its real address.
- Directions pass a place id to Google Maps only when it is Google's own.
- "Directions" opened Google Maps at the pin's coordinates, which Maps names after the nearest landmark. It now asks for the place by name and address (and Google's place id when known), so Maps opens the place itself.
- Downloads that need separate video and audio merged (common on Instagram) failed on machines without a system ffmpeg: yt-dlp now uses the same ffmpeg as the rest of the app, including the copy bundled with imageio-ffmpeg. With no ffmpeg at all it asks only for ready-made files, and the error says to install ffmpeg instead of suggesting cookies.

### Changed
- Every category emoji sits on the same warm tile, so lists read as one family; the place card reuses the shared category badge instead of drawing its own.
- The app always uses its light theme, whatever the system's appearance setting.
- A lighter, warmer look: linen and cream grounds, a deep sage for actions, green-black ink, cards with a soft green-tinted shadow, and Playpen Sans Hebrew (handwritten) for headings. Every text pair passes 4.5:1, which also fixes white text on the old pink buttons. The dark theme follows the same palette. The icon keeps its hibiscus pin on a linen tile with a sage screen.

### Added
- Places appear while a video is still being analysed. A fast model (Haiku) reads the title and description as soon as the video is downloaded, in parallel with transcription and OCR, so places listed there are on the map within seconds. Each place is published the moment it is pinned, and web research keeps pinning the rest in the background, 6 at a time.
- The full analysis has the final word: its places and reasons replace the description's guesses, keeping pins already found. If it fails, the description's places are kept with a warning instead of failing the job.

### Changed
- The pipeline is split into focused modules: `services/backends.py` (choosing the LLM), `services/research.py` (web research and pinning), `services/draft.py` (the result while it is built), and `domain/names.py` (one place-name key for the whole app).
- The map looks and feels more like Google Maps: a colourful map style (OpenFreeMap Liberty), each place as its emoji in a white circle with its name beside it, names that would collide hidden until you zoom in, and no numbers.
- Tapping a pin opens what the app saved about the place: category, city, why, the video it came from, and buttons for directions and Google Maps.
- The user's location shows as a blue dot, with a button to jump to it; when they're near the places, the map frames both.
- Everything follows the app's language: switching to English reruns the open results in English (cached per language), and city names follow too. The demo speaks both languages.
- The header and tab bar keep one layout in both languages, so switching language doesn't move them.
- A new account starts with only what its owner ran: the searches and saves from the same browser before signing in. It no longer inherits the server's earlier no-account history (demo runs, tests).
- `scrollspot reset-account EMAIL` gives an account a fresh start; its history goes back to the no-account history, nothing is deleted.
- New home page copy: "מסרטון לGoogle Maps", a shorter, warmer line under it, and "מצאו את המקומות".
- The app icon shows a For You style video feed: the place pin on a full-screen video, like/comment/share on the side, a caption, and a finger swiping up. The stray lines around the pin are gone.
- Categories use emoji (🍽️ ☕ 🍕 🌅…) on tiles, labels and the filter chips.
- Lists fold: each city is a collapsible list, and each category inside it folds too.
- Every recommendation says which video it came from ("מתוך:" and the link).
- Sign-in is always offered: in the header, and as a card on the home page. Without a Google client ID the sheet explains how to turn it on.
- The progress screen lists every step and ticks them off.
- Recent searches show the last 3, with how long ago.
- `make start`, `make demo` and `make web` install new frontend packages after a pull.
- New look: an original design inspired by modern travel planners. White space, one hibiscus accent, Fredoka for headings and Assistant for text, card-style places with a colour per category, and a side-by-side map and list on wide screens.
- New illustrated app icon: a phone in iOS-style line art with a map pin and a finger scrolling it.
- Saved places show a green "saved" state instead of a faded button.

### Added
- Accounts: Sign in with Google (identity only), history and lists per user on every device, guests that become accounts without losing anything, and the install's earlier single-user data going to its first account. Jobs and places are isolated per user.
- Web research for places the map can't pin: Claude searches the web, confirms the place matches the video, and returns its official name and street address, which is then put on the map. The page that confirmed it is shown next to the place.
- When a place isn't found, its pin falls back to the landmark the video named, marked as approximate.
- Research handles events and pop-ups by pinning the venue where they take place, searches name variations, and pins by address, then venue, then coordinates read from a page, refusing anything outside the video's area. Research outcomes are logged.

- Lists are split into categories with icons inside each city.
- Every place has a short note (why it was recommended, and the video link) to copy into the place's note in Google Maps, from the list, the results or the guided flow.
- With a Google Places key, every link opens exactly one place, including places found by web research. Without one, links are narrowed by the street address.

### Fixed
- Map tiles didn't render: MapLibre's worker wasn't served after the build.
- A different place with a similar name could be pinned, and the Google Maps link was built from its address. Clearly different matches are now rejected, links search for what the video said, and the prompt forbids swapping in better-known names.
- OpenCV is pinned to a release with wheels for macOS 13+.

## [0.3.0] - 2026-12-06

A new web app, and a backend built to run for many users.

### Added
- Web app rebuilt in React 19, TypeScript, Vite and Tailwind CSS 4: Hebrew and English, dark mode, installable as a PWA, map pins with MapLibre.
- Guided "Add to Google Maps" flow that walks through places one at a time and tracks what is already in Google Maps.
- Share target: on Android, sharing a video to ScrollSpot starts the search; `/share?url=` serves iOS Shortcuts.
- Typed API client generated from the OpenAPI schema, with a CI check that the two stay in sync.
- Postgres support through SQLAlchemy 2 with Alembic migrations; SQLite stays the default.
- Redis job queue with `scrollspot worker` processes that scale independently of the API.
- Demo mode (`make demo`, `scrollspot serve --demo`) with sample results and no keys.
- `scrollspot migrate` and `scrollspot openapi` commands.
- Docker Compose stack with the API, two workers, Postgres and Redis; multi-stage image that also builds the web app.
- CI runs the storage tests on Postgres and checks the frontend (types, lint, tests, build).

### Changed
- Monorepo: `backend/` (Python, managed with uv and a lockfile) and `frontend/`.
- Backend reorganized into domain, services, adapters and API layers, with ports and a composition root.
- API split into routers; responses mark always-present fields as required in the schema.
- Every user-facing table has an `owner` column, ready for accounts.

### Migration
- The first migration copies saved places and job history from the 0.2 SQLite schema, then drops the old tables.

## [0.2.0] - 2026-12-06

Renamed from **reel2map** to **ScrollSpot**, the name of the product it is growing into.

### Added
- SQLite storage for jobs, saved lists and a 30-day result cache keyed by normalized URL.
- Verification of every map pin: name similarity, distance outliers, not-found and low-confidence flags.
- Prometheus metrics (stage timings, jobs, places, cache hits, LLM tokens and cost) and JSON logs.
- Evaluation harness with precision, recall and F1, plus a synthetic test set generator.
- Local files as input (video, image or folder) for offline testing.
- Web app: several links at once, analysis history, Leaflet maps for results and saved lists.
- Docker Compose setup with a persistent data volume and a health check.
- Type checking with mypy, an 85% coverage gate, a Docker build job, pre-commit hooks, Dependabot.
- End-to-end test that runs real frame selection and OCR on generated clips.

### Changed
- Package, CLI command and settings prefix are now `scrollspot` / `SCROLLSPOT_`.

### Fixed
- Synthetic clips drew long names wider than the frame, so OCR could not read them.

### Migration
- Old `REEL2MAP_` settings are still read, and an existing `reel2map.db` is copied on first run.

## [0.1.0] - 2026-11-25

First release as reel2map.

### Added
- Pipeline: yt-dlp download, faster-whisper transcription, ffmpeg scene-based frame selection with near-duplicate removal, RapidOCR, LLM extraction, geocoding.
- Three LLM backends: Claude API, Claude Code (runs on a Claude plan login) and a free local model through Ollama.
- Geocoding with Google Places or OpenStreetMap Nominatim.
- CSV, KML, GeoJSON and JSON export; Typer CLI; FastAPI REST API; Hebrew web app with saved lists.
- Works without a system ffmpeg (bundled static build).

[0.3.0]: https://github.com/MayaLandman/scroll-spot/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/MayaLandman/scroll-spot/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/MayaLandman/scroll-spot/releases/tag/v0.1.0
