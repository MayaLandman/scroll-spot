"""ScrollSpot as the way into Google Maps: out as lists, back as marks.

Out: saved places become a list the user saves in Google Maps (`save_to_maps`), with
Google's place id stored on each place so links open exactly it. Back: the user links
their Google Maps lists by their share links, and every saved place found in
one is marked as added, on every sync, with no box to tick.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from typing import Protocol
from urllib.parse import quote_plus

import httpx

from scrollspot.adapters.llm.translate import Classifier, ListJudge
from scrollspot.adapters.maps.google_places import NEAR_METRES
from scrollspot.adapters.maps.maps_tools import MapsTools, NameQuery
from scrollspot.adapters.maps.matching import SHORTLIST, shortlist_url
from scrollspot.adapters.maps.shared_lists import ListUnavailable
from scrollspot.domain.categories import (
    CATEGORIES,
    CategoryName,
    guess_category,
    known_category,
    refines,
)
from scrollspot.domain.geo import metres
from scrollspot.domain.google import (
    GoogleList,
    GoogleListSummary,
    GooglePlace,
    GoogleState,
    LinkedList,
    ListEntry,
    MapsListLink,
    SaveToMaps,
    follows_list,
    found_in,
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
    GoogleListRepository,
    PlaceFinder,
    PlaceRepository,
    PreferenceRepository,
)
from scrollspot.domain.preferences import ListsBy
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
        for start in range(0, len(group), MapsTools.BATCH):
            yield code, group[start : start + MapsTools.BATCH]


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


def _kind_of(lst: GoogleList, inside: list[SavedPlace]) -> CategoryName | None:
    """The kind of place a list is for: named in its title ("Street food"), or shared by
    most of the saved places in it."""
    named = guess_category(lst.title)
    if named or not inside:
        return named
    kinds = [p.category for p in inside]
    top = max(set(kinds), key=kinds.count)
    return top if top != "other" and kinds.count(top) >= 0.6 * len(kinds) else None


def _fitting(
    lst: GoogleList, inside: list[SavedPlace], saved: list[SavedPlace], lists_by: ListsBy
) -> list[SavedPlace]:
    """Saved places that belong in a list but aren't in it, by how the user organises
    lists. By kind, a list of one kind takes that kind's places wherever they are. By
    place, a list takes the places near its own (of its kind, if it is a list of one). By
    both, the places of its kind near its own. A list of no one kind takes nothing by kind
    or both: it is no list of the kind the user makes."""
    kind = _kind_of(lst, inside)
    pins = [(g.lat, g.lon) for g in lst.places if g.lat is not None and g.lon is not None]
    if (lists_by != "place" and kind is None) or (lists_by != "kind" and not pins):
        return []
    ids = {p.id for p in inside}

    def near(p: SavedPlace) -> bool:
        if p.lat is None or p.lon is None:
            return False
        return any(metres((p.lat, p.lon), pin) <= SUGGEST_KM * 1000 for pin in pins)

    def fits(p: SavedPlace) -> bool:
        return (kind is None or p.category == kind) and (lists_by == "kind" or near(p))

    return [p for p in saved if p.id not in ids and fits(p)]


class GoogleService:
    def __init__(
        self,
        places: PlaceRepository,
        lists: GoogleListRepository,
        tools: MapsTools | None,
        reader: ListReader,
        library: Library,
        classifier: Classifier | None = None,
        finder: PlaceFinder | None = None,
        preferences: PreferenceRepository | None = None,
        judge: ListJudge | None = None,
    ) -> None:
        self.places = places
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
        return SaveToMaps(links=_shortlists(found), unresolved=unresolved)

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
        lists_by = self._lists_by(owner)
        judged = self.judge is not None
        return GoogleState(
            enabled=self.tools is not None,
            lists=[self._linked(lst, saved, lists_by, judged) for lst in self.lists.all(owner)],
            marked=marked,
            added=added,
            errors=errors or [],
        )

    def link(self, owner: str, url: str) -> GoogleState:
        """Link a list by its share link, and save its places to My lists. The list is
        kept once its places are in, so it never shows half there ("0 in My lists") while
        a long one comes in. `ListUnavailable` if it can't be read."""
        lst = self.reader.read(url)
        added = self._import(owner, lst)
        if not lst.places:  # nothing came in, so nothing kept it yet
            self.lists.save(lst, owner)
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
            kept = {"imported": lst.imported, "fits": lst.fits}
            fresh = self.lists.save(fresh.model_copy(update=kept), owner)
            added += self._import(owner, fresh)
        self._fill_gaps(owner)
        self._notes(owner)
        self._judge(owner)
        return self.state(owner, marked=self._mark(owner), errors=errors, added=added)

    def unlink(self, owner: str, list_id: str) -> bool:
        return self.lists.delete(list_id, owner)

    def import_missing(self, owner: str, list_id: str) -> int:
        """Save every place in a Google list that isn't saved here, including ones removed
        from My lists since they were first imported."""
        lst = next((x for x in self.lists.all(owner) if x.id == list_id), None)
        if lst is None:
            raise KeyError(list_id)
        added = self._import(owner, lst, again=True)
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
        why it was saved, its category from its name or the list's title, and the city
        and country the lists already use nearby. They are marked as in Google Maps."""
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
            self.places.update(p.id, owner, in_google=True)
        imported = sorted({*lst.imported, *(g.key for g in lst.places)})
        if imported != lst.imported:
            self.lists.save(lst.model_copy(update={"imported": imported}), owner)
        return len(added)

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
        return NewPlace(
            name=g.name,
            category=self._category(g.name, why, lst.title),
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

    def _category(self, name: str, note: str | None, title: str | None) -> CategoryName:
        """A place's category from its name ("Colom Restaurant"). The list's title
        ("Gelato in Rome") is only a hint: with the fast model, it decides, title and note
        in hand; without it, the title's kind is the best guess. Never the note's words
        alone: a note is free text, and "בר ושני המליצו" is two friends, not a bar."""
        own = guess_category(name)
        if own or self.classifier is not None:
            return own or "other"
        return guess_category(title) or "other"

    @staticmethod
    def _recategorised(place: SavedPlace, title: str | None) -> CategoryName | None:
        """A place's category put right, None where it stands. Any place: a "restaurant"
        whose name says what kind ("Sorbillo Pizzeria", "Zuma sushi bar"). A place from a
        list (its title in hand): what its name says, else the list's kind, where the
        list's says more ("Pizzerias" of a restaurant) or only words of its note gave the
        one it has (a "bar" from a friend called Bar)."""
        named = guess_category(place.name)
        if named:
            if named == place.category:
                return None
            return named if title is not None or refines(named, place.category) else None
        listed = guess_category(title) if title else None
        if not listed or listed == place.category:
            return None
        by_note = place.category != "other" and guess_category(place.why) == place.category
        return listed if by_note or refines(listed, place.category) else None

    def _fill_gaps(self, owner: str) -> None:
        """Places saved without a country or a category get them (the country of a saved
        place nearby or of the point, the category from the name or the list's title), and
        a video link written in a place's note becomes its video."""
        saved = self.places.all(owner)
        titles = {lst.url: lst.title for lst in self.lists.all(owner) if lst.url}
        for place in saved:
            update: dict[str, object] = {}
            why, videos = video_links(place.why)
            if videos:
                update["why"] = why
                update["sources"] = [*videos, *(s for s in place.sources if s not in videos)]
            title = next((titles[s] for s in place.sources if s in titles), None)
            if place.category == "other":
                category = self._category(place.name, place.why, title)
                if category != "other":
                    update["category"] = category
            elif fixed := self._recategorised(place, title):
                update["category"] = fixed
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
        self._classify(owner, titles)

    def _classify(self, owner: str, titles: dict[str, str]) -> None:
        """Places no word gave a category to ("Bao Bao - Ravioleria") are categorised by
        the fast model, from their name, note and list, once per run; and so are places
        whose list names another kind than theirs (a "market" in the list "Supermarkets"):
        the model, which knows the place, says which is right."""
        if self.classifier is None:
            return
        kinds = {url: guess_category(title) for url, title in titles.items()}

        def disagrees(place: SavedPlace) -> bool:
            listed = next((kinds[s] for s in place.sources if kinds.get(s)), None)
            return (
                listed is not None
                and listed != place.category
                and guess_category(place.name) is None
                and not refines(listed, place.category)
                and not refines(place.category, listed)
            )

        todo = [
            p
            for p in self.places.all(owner)
            if (p.category == "other" or disagrees(p)) and p.id not in self._classified
        ][:CLASSIFY_BATCH]
        if not todo:
            return
        self._classified.update(p.id for p in todo)
        asked = [
            {
                "name": p.name,
                "note": p.why,
                "list": next((titles[s] for s in p.sources if s in titles), ""),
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

    def _lists_by(self, owner: str) -> ListsBy:
        return self.preferences.get(owner).lists_by if self.preferences else "kind"

    def _judge(self, owner: str) -> None:
        """The places each list's kind and area offer it, judged by the fast model as the
        list's keeper would (a list of supermarkets takes no Christmas market; it knows the
        places, the words can't). Each verdict is kept with the list and asked once; a
        place not judged yet isn't offered."""
        if self.judge is None:
            return
        saved = self.places.all(owner)
        lists_by = self._lists_by(owner)
        for lst in self.lists.all(owner):
            inside = [p for p in saved if any(same_place(p, g) for g in lst.places)]
            todo = [p for p in _fitting(lst, inside, saved, lists_by) if p.id not in lst.fits]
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
            fits = {**lst.fits, **{p.id: v for p, v in zip(todo, verdicts, strict=True)}}
            self.lists.save(lst.model_copy(update={"fits": fits}), owner)

    @staticmethod
    def _linked(
        lst: GoogleList, saved: list[SavedPlace], lists_by: ListsBy, judged: bool
    ) -> LinkedList:
        inside = [p for p in saved if any(same_place(p, g) for g in lst.places)]
        missing = sum(1 for g in lst.places if not any(same_place(p, g) for p in saved))
        return LinkedList(
            list=GoogleListSummary.of(lst),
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
                for p in _fitting(lst, inside, saved, lists_by)
                if lst.fits.get(p.id, not judged)
            ][:SUGGEST_MAX],
        )
