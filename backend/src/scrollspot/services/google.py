"""ScrollSpot as the way into Google Maps: out as lists, back as marks.

Out: saved places become a list the user saves in Google Maps (`save_to_maps`), with
Google's place id stored on each place so links open exactly it. Back: the user links
their Google Maps lists by their share links, and every saved place found in
one is marked as added, on every sync, with no box to tick.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable, Iterator, Sequence
from typing import Literal, NamedTuple, Protocol
from urllib.parse import quote_plus

import httpx

from scrollspot.domain.categories import (
    CATEGORIES,
    GENERAL_KIND,
    CategoryName,
    guess_category,
    kind_named,
    known_category,
    refines,
)
from scrollspot.domain.geo import NEAR_METRES, metres
from scrollspot.domain.google import (
    LANGUAGES,
    NAMES_PER_RESOLVE,
    GoogleList,
    GoogleListSummary,
    GooglePlace,
    GoogleState,
    LinkedList,
    ListEntry,
    ListUnavailable,
    MapsListLink,
    NameQuery,
    SaveToMaps,
    came_in_with,
    follows_list,
    found_in,
    language_of,
    same_place,
)
from scrollspot.domain.library import (
    ListNote,
    NewPlace,
    SavedPlace,
    has_hebrew,
    note_words,
    video_links,
)
from scrollspot.domain.names import city_country
from scrollspot.domain.ports import (
    Classifier,
    GoogleListRepository,
    ListJudge,
    NameResolver,
    PlaceFinder,
    PlaceRepository,
    PreferenceRepository,
    Translator,
)
from scrollspot.domain.preferences import KindsDetail, ListsBy, Preferences
from scrollspot.domain.urls import SHORTLIST, shortlist_url
from scrollspot.services.library import Library

log = logging.getLogger(__name__)

STALE_SECONDS = 300


class GoogleNotConfigured(Exception):
    pass


class ListReader(Protocol):
    def read(self, url: str) -> GoogleList: ...


def _query(place: SavedPlace) -> str:
    """What Google is asked: the name, then where it is, without saying anything twice."""
    parts = [place.name]
    for where in (place.address or place.city, place.country):
        if where and where.casefold() not in ", ".join(parts).casefold():
            parts.append(where)
    return ", ".join(parts)


def _address_query(place: SavedPlace) -> str | None:
    """A place's address for Google to find where its name is unknown (a fair, a pop-up,
    a stall at a street number), as an address reads: without the notes in brackets and
    the parts said twice ("זרחין 13 (ליד Augie's), רעננה, זרחין 13" is "זרחין 13,
    רעננה"), and with its city and country where it is only a street. None for a place
    with no address but its city."""
    address = re.sub(r"\s*\([^)]*\)", "", place.address or "")
    parts = list(dict.fromkeys(part.strip() for part in address.split(",") if part.strip()))
    if not parts or [p.casefold() for p in parts] == [(place.city or "").casefold()]:
        return None
    if len(parts) == 1:
        parts += [where for where in (place.city, place.country) if where]
    return ", ".join(parts)


def _shortlists(found: dict[str, str]) -> list[MapsListLink]:
    """Google's places as few shortlist links as hold them, whatever country each is in;
    saved places that are one place in Google go in its link together."""
    by_google: dict[str, list[str]] = {}
    for saved_id, google_id in found.items():
        by_google.setdefault(google_id, []).append(saved_id)
    ids = list(by_google)
    return [
        MapsListLink(
            url=shortlist_url(part),
            place_ids=[s for g in part for s in by_google[g]],
            count=len(part),
        )
        for part in (ids[i : i + SHORTLIST] for i in range(0, len(ids), SHORTLIST))
    ]


def _by_country(places: list[SavedPlace]) -> Iterator[tuple[str | None, list[SavedPlace]]]:
    """Batches of at most 20 from one country each, so Google can be told the region."""
    countries: dict[str | None, list[SavedPlace]] = {}
    for p in places:
        countries.setdefault(p.country_code, []).append(p)
    for code, group in countries.items():
        for start in range(0, len(group), NAMES_PER_RESOLVE):
            yield code, group[start : start + NAMES_PER_RESOLVE]


def _maps_url(place: GooglePlace) -> str:
    url = "https://www.google.com/maps/search/?api=1&query=" + quote_plus(
        ", ".join(x for x in (place.name, place.address) if x)
    )
    return url + (f"&query_place_id={place.place_id}" if place.place_id else "")


def _entry(list_id: str, g: GooglePlace, place: SavedPlace | None) -> ListEntry:
    return ListEntry(
        name=g.name,
        address=g.address,
        note=g.note,
        saved_id=place.id if place else None,
    )


def _taken(place: SavedPlace, note: str) -> SavedPlace:
    """A place with a list's note as its own: its words as the note, its video links
    among the place's videos (as on import)."""
    why, videos = video_links(note)
    sources = [*place.sources, *(v for v in videos if v not in place.sources)]
    return place.noted(why).model_copy(update={"sources": sources})


def _nearest(saved: list[SavedPlace], g: GooglePlace, km: float = 25) -> SavedPlace | None:
    """The saved place with a city closest to a list's place, within `km`."""
    if g.lat is None or g.lon is None:
        return None
    here = (g.lat, g.lon)
    best: tuple[float, SavedPlace] | None = None
    for p in saved:
        if p.lat is None or p.lon is None or not p.city:
            continue
        distance = metres((p.lat, p.lon), here)
        if distance <= km * 1000 and (best is None or distance < best[0]):
            best = (distance, p)
    return best[1] if best else None


CLASSIFY_BATCH = 40
# Places the model judges for one list in a run.
JUDGE_BATCH = 30
SUGGEST_KM = 15
SUGGEST_MAX = 20


# Places of a list the model sees when reading what the list is for.
KIND_SAMPLE = 12


Shown = Callable[[CategoryName], CategoryName]


def _as_is(kind: CategoryName) -> CategoryName:
    return kind


def _shown_kind(detail: KindsDetail, apart: set[CategoryName]) -> Shown:
    """A place's kind as the user divides kinds: generally, a specific kind is its general
    one (a pizzeria a restaurant), unless the user keeps a list of the specific kind
    ("סושי"), which stands apart; specifically, each as it is."""

    def shown(kind: CategoryName) -> CategoryName:
        general = GENERAL_KIND.get(kind)
        return general if detail == "general" and general and kind not in apart else kind

    return shown


class Fit(NamedTuple):
    """How the user divides places, for what each list is offered: how their lists are
    organised, and each place's kind as they divide kinds."""

    lists_by: ListsBy
    shown: Shown


def _most_kind(inside: list[SavedPlace], shown: Shown = _as_is) -> CategoryName | None:
    """The kind most of a list's saved places share, if one does."""
    if not inside:
        return None
    kinds = [shown(p.category) for p in inside]
    top = max(set(kinds), key=kinds.count)
    return top if top != "other" and kinds.count(top) >= 0.6 * len(kinds) else None


def _kind_of(
    lst: GoogleList, inside: list[SavedPlace], shown: Shown = _as_is
) -> CategoryName | None:
    """The kind of place a list is for: as its title says ("Street food", "מאפים" 🥐), or
    shared by most of the saved places in it."""
    return lst.titled_kind or _most_kind(inside, shown)


Entry = tuple[GoogleList, GooglePlace]
Section = Literal["kind", "own"] | None


def _holding(lists: list[GoogleList], saved: list[SavedPlace]) -> dict[str, list[Entry]]:
    """By saved place id, the linked lists it is in, and it in each."""
    held: dict[str, list[Entry]] = {}
    for lst in lists:
        for place in saved:
            entry = next((g for g in lst.places if same_place(place, g)), None)
            if entry is not None:
                held.setdefault(place.id, []).append((lst, entry))
    return held


def _saved_from(sources: list[str], lists: list[GoogleList]) -> list[GoogleList]:
    """The linked lists among a place's sources: those it was saved from, the first first."""
    by_url = {lst.url: lst for lst in lists if lst.url}
    return [by_url[s] for s in sources if s in by_url]


def _sections(lists: list[GoogleList]) -> dict[str, Section]:
    """Each list's part in the user's division of places (`GoogleList.section`), one list
    the whole of a kind: of two that would be ("גלידה" and "Gelato"), the one named for
    it, then the bigger, then the first linked; the others are kinds of their own."""
    sections = {lst.id: lst.section for lst in lists}
    ranked = sorted(  # stable: the order linked breaks a tie
        (lst for lst in lists if sections[lst.id] == "kind"),
        key=lambda lst: (kind_named(lst.title) != lst.titled_kind, -len(lst.places)),
    )
    taken: set[CategoryName | None] = set()
    for lst in ranked:
        if lst.titled_kind in taken:
            sections[lst.id] = "own"
        taken.add(lst.titled_kind)
    return sections


def _settled_kind(kind: CategoryName, name: str, listed: Sequence[CategoryName]) -> CategoryName:
    """A place's kind as the user files it. Saved from a list of one kind, it is that
    kind, the first such list's: a hotel saved from "בתי קפה" for its breakfast is a café,
    whatever its name or the video says. It keeps its own where that is one of them or a
    closer kind of one (a sushi place in "Restaurants"), and takes a list's that says more
    of it (a restaurant in "Pizzerias"). A place saved before it was in a list keeps its
    kind; its name decides where it says more ("Zuma sushi bar", saved as a restaurant),
    or where nothing did."""
    if listed:
        closer = next((k for k in listed if refines(k, kind)), None)
        if closer:
            return closer
        if any(kind == k or refines(kind, k) for k in listed):
            return kind
        return listed[0]
    named = guess_category(name)
    return named if named and (kind == "other" or refines(named, kind)) else kind


def _fitting(
    lst: GoogleList,
    inside: list[SavedPlace],
    saved: list[SavedPlace],
    fit: Fit,
    filed: set[str],
) -> list[SavedPlace]:
    """Saved places that belong in a list but aren't in it, by how the user divides places
    (`Fit`: a pizzeria is for "מסעדות" where kinds are divided generally). By kind, a list
    of one kind takes that kind's places wherever they are. By
    place, a list takes the places near its own (of its kind, if it is a list of one). By
    both, the places of its kind near its own. A list of no one kind takes nothing by kind
    or both: it is no list of the kind the user makes. Never a place already in one of
    the user's lists (`filed`: one filed in "מסעדות איטלקיות" is not for "מסעדות"), nor
    one the user said is not for this list."""
    lists_by = fit.lists_by
    kind = _kind_of(lst, inside, fit.shown)
    pins = [(g.lat, g.lon) for g in lst.places if g.lat is not None and g.lon is not None]
    if (lists_by != "place" and kind is None) or (lists_by != "kind" and not pins):
        return []
    ids = {p.id for p in inside}

    def near(p: SavedPlace) -> bool:
        if p.lat is None or p.lon is None:
            return False
        return any(metres((p.lat, p.lon), pin) <= SUGGEST_KM * 1000 for pin in pins)

    def fits(p: SavedPlace) -> bool:
        return (kind is None or fit.shown(p.category) == kind) and (lists_by == "kind" or near(p))

    out = ids | filed | set(lst.declined)
    return [p for p in saved if p.id not in out and fits(p)]


def _filed(lists: list[GoogleList], saved: list[SavedPlace]) -> set[str]:
    """The saved places in any of the linked lists."""
    return {p.id for p in saved if found_in(p, lists)}


class GoogleService:
    def __init__(
        self,
        places: PlaceRepository,
        lists: GoogleListRepository,
        tools: NameResolver | None,
        reader: ListReader,
        library: Library,
        classifier: Classifier | None = None,
        finder: PlaceFinder | None = None,
        preferences: PreferenceRepository | None = None,
        judge: ListJudge | None = None,
        translator: Translator | None = None,
    ) -> None:
        self.places = places
        self.translator = translator
        self.preferences = preferences
        self.judge = judge
        self.lists = lists
        self.tools = tools
        self.finder = finder
        self.reader = reader
        self.library = library
        self.classifier = classifier
        # Places the model was asked about in this run, so "other" isn't asked again.
        self._classified: set[str] = set()

    # --- out -------------------------------------------------------------------------

    def save_to_maps(self, owner: str, place_ids: list[str]) -> SaveToMaps:
        if self.tools is None:
            raise GoogleNotConfigured
        saved = {p.id: p for p in self.places.all(owner)}
        chosen = [saved[i] for i in dict.fromkeys(place_ids) if i in saved]
        found: dict[str, str] = {}  # saved place -> Google's id
        unresolved: list[str] = []
        finding = self.finder is not None
        # One request per country and 20 names (Google's limit): the region helps it.
        for region, batch in _by_country(chosen):
            answer = self.tools.resolve([NameQuery(_query(p)) for p in batch], region=region)
            unsure = answer.unsure or [None] * len(batch)
            for place, google_id, guess in zip(batch, answer.place_ids, unsure, strict=True):
                if not google_id and finding:
                    try:
                        google_id = self._find(place, owner)
                    except httpx.HTTPError as e:  # its daily limit, say: the rest wait too
                        log.warning("finding places by name near their pins stopped: %s", e)
                        finding = False
                if google_id:
                    found[place.id] = google_id
                    if google_id != place.google_place_id:
                        self.places.update(place.id, owner, google_place_id=google_id)
                    continue
                unresolved.append(place.id)
                if guess and guess == place.google_place_id:
                    # Kept from an earlier save, when Google's guesses were taken for places.
                    self.places.update(place.id, owner, google_place_id=None)
        for place_id, google_id in self._by_address(owner, saved, unresolved).items():
            found[place_id] = google_id
            unresolved.remove(place_id)
        return SaveToMaps(links=_shortlists(found), unresolved=unresolved)

    def _by_address(
        self, owner: str, saved: dict[str, SavedPlace], unfound: list[str]
    ) -> dict[str, str]:
        """Google's ids for the addresses of places it knows by no name (a Hanukkah fair at
        a café's address): the place goes into the list as its address, Google sure of it,
        and Google's id is kept for marking it once it is in a list."""
        if self.tools is None:
            return {}
        asked = [saved[i] for i in unfound if _address_query(saved[i])]
        found: dict[str, str] = {}
        for region, batch in _by_country(asked):
            queries = [NameQuery(_address_query(p) or "") for p in batch]
            try:
                answer = self.tools.resolve(queries, region=region)
            except httpx.HTTPError as e:  # its daily limit, say: the rest stay unfound
                log.warning("finding places by their address stopped: %s", e)
                break
            for place, google_id in zip(batch, answer.place_ids, strict=True):
                if google_id:
                    found[place.id] = google_id
                    self.places.update(place.id, owner, google_place_id=google_id)
        return found

    def _find(self, place: SavedPlace, owner: str) -> str | None:
        """Google's id for a place by its name, pin and town. Found away from its pin (a
        wrong one), the place takes Google's pin and address."""
        if self.finder is None or place.lat is None or place.lon is None:
            return None
        found = self.finder.find(place.name, place.lat, place.lon, place.city)
        if found is None or found.place_id is None:
            return None
        if (
            found.lat is not None
            and found.lon is not None
            and metres((place.lat, place.lon), (found.lat, found.lon)) > NEAR_METRES
        ):
            address = found.address or place.address
            self.places.update(place.id, owner, lat=found.lat, lon=found.lon, address=address)
        return found.place_id

    # --- back ------------------------------------------------------------------------

    def state(
        self, owner: str, marked: int = 0, errors: list[str] | None = None, added: int = 0
    ) -> GoogleState:
        saved = self.places.all(owner)
        judged = self.judge is not None
        lists = self.lists.all(owner)
        sections = _sections(lists)
        fit = self._fit(owner, lists, sections)
        filed = _filed(lists, saved)
        return GoogleState(
            enabled=self.tools is not None,
            lists=[self._linked(lst, saved, fit, judged, sections[lst.id], filed) for lst in lists],
            marked=marked,
            added=added,
            errors=errors or [],
        )

    def link(self, owner: str, url: str) -> GoogleState:
        """Link a list by its share link, and save its places to My lists. The list is
        kept once its places are in, so it never shows half there ("0 in My lists") while
        a long one comes in. `ListUnavailable` if it can't be read."""
        lst = self._with_titles(self._with_kinds([self.reader.read(url)]))[0]
        added = self._import(owner, lst)
        lst = lst.with_imported(lst.places)

        def linked_again(kept: GoogleList) -> GoogleList:
            return lst.model_copy(update={"declined": kept.declined, "fits": kept.fits})

        if self.lists.change(lst.id, owner, linked_again) is None:
            self.lists.save(lst, owner)
        self._fill_gaps(owner)
        self._notes(owner)
        self._judge(owner)
        return self.state(owner, marked=self._mark(owner), added=added)

    def sync(self, owner: str, force: bool = False) -> GoogleState:
        """Read linked lists again (those not read in the last few minutes): places added
        to them in Google Maps since are saved to My lists, and saved places found in them
        are marked. A list that can't be read keeps its last copy and is named in
        `errors`."""
        errors = []
        added = 0
        for lst in self.lists.all(owner):
            if lst.source != "link" or not lst.url:
                continue
            if not force and time.time() - lst.synced_at < STALE_SECONDS:
                continue
            try:
                fresh = self.reader.read(lst.url)
            except ListUnavailable as e:
                log.warning("google list unreadable", extra={"list": lst.id, "error": str(e)})
                errors.append(lst.title)
                continue
            read = self._reread(owner, fresh)
            if read is None:  # unlinked while it was read
                continue
            added += self._import_kept(owner, read)
        self._read_kinds(owner)
        self._fill_gaps(owner)
        self._notes(owner)
        self._judge(owner)
        return self.state(owner, marked=self._mark(owner), errors=errors, added=added)

    # What was read or judged takes seconds to learn, so it goes on the list as it is by
    # then: one declined or unlinked meanwhile stays so.

    def _reread(self, owner: str, fresh: GoogleList) -> GoogleList | None:
        return self.lists.change(fresh.id, owner, lambda kept: kept.learned(fresh))

    def _learn(self, owner: str, list_id: str, **fields: object) -> None:
        self.lists.change(list_id, owner, lambda kept: kept.model_copy(update=fields))

    def _judged(self, owner: str, list_id: str, fits: dict[str, bool]) -> None:
        self.lists.change(
            list_id,
            owner,
            lambda kept: kept.model_copy(update={"fits": {**kept.fits, **fits}}),
        )

    def decline(self, owner: str, list_id: str, place_id: str) -> bool:
        """The user says a saved place is not for a list: it is never offered for it again.
        False for a list not linked."""

        def without(lst: GoogleList) -> GoogleList:
            declined = list(dict.fromkeys([*lst.declined, place_id]))
            return lst.model_copy(update={"declined": declined})

        return self.lists.change(list_id, owner, without) is not None

    def unlink(self, owner: str, list_id: str) -> bool:
        return self.lists.delete(list_id, owner)

    def import_missing(self, owner: str, list_id: str) -> int:
        """Save every place in a Google list that isn't saved here, including ones removed
        from My lists since they were first imported."""
        lst = next((x for x in self.lists.all(owner) if x.id == list_id), None)
        if lst is None:
            raise KeyError(list_id)
        added = self._import_kept(owner, lst, again=True)
        self._notes(owner)
        return added

    def _notes(self, owner: str) -> None:
        """Bring the linked lists' notes in. A list's note becomes the place's wherever
        nothing else would be lost (`follows_list`): a place with none, one that came from
        the list, one whose note is the list's. Notes that say the same are
        remembered as standing together, so a later change on one side is known as that
        side's."""
        lists = self.lists.all(owner)
        for place in self.places.all(owner):
            current, notes = place, dict(place.list_notes)
            for lst in lists:
                entry = next((g for g in lst.places if same_place(place, g)), None)
                if entry is None or not entry.note or not note_words(entry.note):
                    continue
                if follows_list(current, lst.id, lst.url, entry.note):
                    current = _taken(current, entry.note)
                if current.says(entry.note):
                    notes[lst.id] = ListNote(google=entry.note, app=current.why)
            if current is not place or notes != place.list_notes:
                self._write_notes(owner, place, current, notes)

    def _write_notes(
        self, owner: str, place: SavedPlace, settled: SavedPlace, notes: dict[str, ListNote]
    ) -> SavedPlace | None:
        """Write a place's note as brought in: the fields taking a note changes, and where
        it stands with each list."""
        changed = {
            field: getattr(settled, field)
            for field in ("why", "language", "localized", "sources")
            if getattr(settled, field) != getattr(place, field)
        }
        return self.places.update(place.id, owner, list_notes=notes, **changed)

    def _import(self, owner: str, lst: GoogleList, again: bool = False) -> int:
        """Save a list's new places to My lists, with the note the list keeps for each as
        why it was saved, the kind of place the list is for (`_settled_kind`), and the
        city and country the lists already use nearby. They are marked as in Google
        Maps."""
        saved = self.places.all(owner)
        new = [
            g
            for g in lst.places
            if (again or g.key not in lst.imported) and not any(same_place(p, g) for p in saved)
        ]
        added = (
            self.library.save([self._new_place(g, lst, saved) for g in new], owner) if new else []
        )
        for p in added:
            # Saved from the list, even where its note's video is where it was found.
            sources = p.sources if not lst.url or lst.url in p.sources else [*p.sources, lst.url]
            self.places.update(p.id, owner, in_google=True, sources=sources)
        return len(added)

    def _import_kept(self, owner: str, lst: GoogleList, again: bool = False) -> int:
        """`_import` from a list already linked, which remembers what came from it."""
        added = self._import(owner, lst, again)
        if lst.with_imported(lst.places) != lst:
            self.lists.change(lst.id, owner, lambda kept: kept.with_imported(lst.places))
        return added

    def _new_place(self, g: GooglePlace, lst: GoogleList, saved: list[SavedPlace]) -> NewPlace:
        # The address names a city; the library renames it after the town at the pin.
        city, country = city_country(g.address)
        near = _nearest(saved, g)
        code = near.country_code if near else None
        if near and not city:
            city, country = near.city, near.country
        # A note often carries the video the place came from: it becomes the place's
        # video, watched in the app, and the rest of the note is why it was saved.
        why, videos = video_links(g.note)
        listed = [lst.titled_kind] if lst.titled_kind else []
        return NewPlace(
            name=g.name,
            # Never from the note's words: "בר ושני המליצו" is two friends, not a bar.
            category=_settled_kind(guess_category(g.name) or "other", g.name, listed),
            city=city,
            country=country,
            country_code=code,
            address=g.address,
            why=why,
            language=("he" if has_hebrew(why) else "en") if why else None,
            maps_url=_maps_url(g),
            lat=g.lat,
            lon=g.lon,
            google_place_id=g.place_id,
            source=videos[0] if videos else lst.url,
        )

    def _fill_gaps(self, owner: str) -> None:
        """Places get what they lack or have wrong: the lists they were saved from among
        their sources (for those saved before the list was kept there, `came_in_with`),
        the kind of those lists (`_settled_kind`), a country (a saved place's nearby, or
        the point's), Rome for the Vatican; and a video link written in a place's note
        becomes its video."""
        saved = self.places.all(owner)
        lists = self.lists.all(owner)
        holding = _holding(lists, saved)
        for place in saved:
            update: dict[str, object] = {}
            why, videos = video_links(place.why)
            sources = [*videos, *(s for s in place.sources if s not in videos)]
            if videos:
                update["why"] = why
            for lst, entry in holding.get(place.id, []):
                if lst.url and lst.url not in sources and came_in_with(place, entry):
                    sources.append(lst.url)
            if sources != place.sources:
                update["sources"] = sources
            from_lists = _saved_from(sources, lists)
            listed = list(dict.fromkeys(k for lst in from_lists if (k := lst.titled_kind)))
            kind = _settled_kind(place.category, place.name, listed)
            if kind != place.category:
                update["category"] = kind
            if moved := self.library.out_of_enclave(place):
                # Its town in every language comes with the move, as for a new place.
                named = self.library.town_named(place.model_copy(update=moved))
                update |= {**moved, "localized": named.localized}
            if not place.country_code and place.lat is not None and place.lon is not None:
                near = _nearest(
                    [p for p in saved if p.country_code and p.id != place.id],
                    GooglePlace(name=place.name, lat=place.lat, lon=place.lon),
                )
                if near and near.country_code:
                    update["country_code"], update["country"] = near.country_code, near.country
                else:
                    here = self.library.locality(place.lat, place.lon)
                    if here and here.country_code:
                        update["country_code"], update["country"] = here.country_code, here.country
            if update:
                self.places.update(place.id, owner, **update)
        self._classify(owner, holding)

    def _classify(self, owner: str, holding: dict[str, list[Entry]]) -> None:
        """Places neither a word nor a list gave a kind ("Bao Bao - Ravioleria") are
        categorised by the fast model, from their name, note and list, once per run."""
        if self.classifier is None:
            return
        todo = [
            p
            for p in self.places.all(owner)
            if p.category == "other" and p.id not in self._classified
        ][:CLASSIFY_BATCH]
        if not todo:
            return
        self._classified.update(p.id for p in todo)
        asked = [
            {
                "name": p.name,
                "note": p.why,
                "list": next((lst.title for lst, _ in holding.get(p.id, [])), ""),
            }
            for p in todo
        ]
        try:
            answers = self.classifier.classify(asked, CATEGORIES)
        except Exception as e:  # the model is outside: any failure just waits a run
            log.warning("categories unavailable", extra={"error": str(e)})
            return
        for place, answer in zip(todo, answers, strict=True):
            category = known_category(answer)
            if category not in ("other", place.category):
                self.places.update(place.id, owner, category=category)

    def _read_kinds(self, owner: str) -> None:
        """Read what each linked list is for, and put its title in each language."""
        lists = self.lists.all(owner)
        for before, after in zip(lists, self._with_titles(self._with_kinds(lists)), strict=True):
            if after is not before:
                learned = {f: v for f, v in after if v != getattr(before, f)}
                self._learn(owner, after.id, **learned)

    def _with_kinds(self, lists: list[GoogleList]) -> list[GoogleList]:
        """The lists read by the fast model, from their title, emoji and places, once per
        title: the kind each is for ("מעדניות" 🧀: shops, which no word says alone), and
        whether it is a kind of its own ("סופרים" of shops). A list it can't read now is
        read on a later run; its title's words stand for it meanwhile."""
        todo = [lst for lst in lists if not lst.kind_read]
        if self.judge is None or not todo:
            return lists
        asked = [
            {
                "title": lst.title,
                "emoji": lst.icon or "",
                "places": ", ".join(g.name for g in lst.places[:KIND_SAMPLE]),
            }
            for lst in todo
        ]
        try:
            answers = self.judge.kinds(asked, CATEGORIES)
        except Exception as e:  # the model is outside: any failure just waits a run
            log.warning("list kinds unavailable", extra={"error": str(e)})
            return lists
        read = {lst.id: a for lst, a in zip(todo, answers, strict=True)}

        def kind_read(lst: GoogleList) -> GoogleList:
            kind = known_category(read[lst.id].kind)
            return lst.model_copy(
                update={
                    "kind": None if kind == "other" else kind,
                    "own_kind": read[lst.id].own,
                    "read_title": lst.title,
                }
            )

        return [kind_read(lst) if lst.id in read else lst for lst in lists]

    def _with_titles(self, lists: list[GoogleList]) -> list[GoogleList]:
        """The lists with their titles in each language the app speaks, put in it by the
        fast model once per title ("מסעדות איטלקיות": "Italian restaurants"), so My lists
        reads in one language. A title it can't put now is put on a later run."""
        if self.translator is None:
            return lists
        todo = [lst for lst in lists if lst.titles.get(language_of(lst.title)) != lst.title]
        titles = {lst.id: {language_of(lst.title): lst.title} for lst in todo}
        for language in LANGUAGES:
            asked = [lst for lst in todo if language not in titles[lst.id]]
            if not asked:
                continue
            try:
                put = self.translator.translate([lst.title for lst in asked], language)
            except Exception as e:  # the model is outside: any failure just waits a run
                log.warning("list titles untranslated", extra={"error": str(e)})
                return lists
            for lst, title in zip(asked, put, strict=True):
                titles[lst.id][language] = title
        return [
            lst.model_copy(update={"titles": titles[lst.id]}) if lst.id in titles else lst
            for lst in lists
        ]

    def _mark(self, owner: str) -> int:
        lists = self.lists.all(owner)
        marked = 0
        for place in self.places.all(owner):
            if place.in_google:
                continue
            hit = found_in(place, lists)
            if hit:
                self.places.update(
                    place.id,
                    owner,
                    in_google=True,
                    google_place_id=place.google_place_id or hit.place_id,
                )
                marked += 1
        return marked

    def _fit(self, owner: str, lists: list[GoogleList], sections: dict[str, Section]) -> Fit:
        """How the user divides places: their preferences, and the specific kinds they keep
        a list of, which stand apart however finely they divide kinds."""
        prefs = self.preferences.get(owner) if self.preferences else Preferences()
        apart = {
            k for lst in lists if sections[lst.id] == "kind" and (k := lst.titled_kind) is not None
        }
        return Fit(prefs.lists_by, _shown_kind(prefs.kinds, apart))

    def _judge(self, owner: str) -> None:
        """The places each list's kind and area offer it, judged by the fast model as the
        list's keeper would (a list of supermarkets takes no Christmas market; it knows the
        places, the words can't). Each verdict is kept with the list and asked once; a
        place not judged yet isn't offered."""
        if self.judge is None:
            return
        saved = self.places.all(owner)
        lists = self.lists.all(owner)
        fit = self._fit(owner, lists, _sections(lists))
        filed = _filed(lists, saved)
        for lst in lists:
            inside = [p for p in saved if any(same_place(p, g) for g in lst.places)]
            fitting = _fitting(lst, inside, saved, fit, filed)
            todo = [p for p in fitting if p.id not in lst.fits]
            todo = todo[:JUDGE_BATCH]
            if not todo:
                continue
            asked = [
                {"name": p.name, "kind": p.category, "city": p.city or "", "note": p.why}
                for p in todo
            ]
            try:
                verdicts = self.judge.fits(lst.title, [g.name for g in lst.places][:30], asked)
            except Exception as e:  # the model is outside: any failure just waits a run
                log.warning("list fit unavailable", extra={"list": lst.id, "error": str(e)})
                continue
            fits = {p.id: v for p, v in zip(todo, verdicts, strict=True)}
            self._judged(owner, lst.id, fits)

    @staticmethod
    def _linked(
        lst: GoogleList,
        saved: list[SavedPlace],
        fit: Fit,
        judged: bool,
        section: Section,
        filed: set[str],
    ) -> LinkedList:
        inside = [p for p in saved if any(same_place(p, g) for g in lst.places)]
        missing = sum(1 for g in lst.places if not any(same_place(p, g) for p in saved))
        kind = _kind_of(lst, inside, fit.shown)
        return LinkedList(
            list=GoogleListSummary.of(lst),
            kind=kind,
            kind_from="title" if lst.titled_kind else "places" if kind else None,
            section=section,
            matched=len(inside),
            missing=missing,
            entries=[
                _entry(lst.id, g, next((p for p in saved if same_place(p, g)), None))
                for g in lst.places
            ],
            # Judged by the model where there is one: only places it said belong; without
            # one, what the kind and the area offer.
            suggested=[
                p.id
                for p in _fitting(lst, inside, saved, fit, filed)
                if lst.fits.get(p.id, not judged)
            ][:SUGGEST_MAX],
        )
