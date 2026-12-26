import { clsx } from "clsx";
import {
  Check,
  ChevronDown,
  LayoutGrid,
  Link2,
  List as ListIcon,
  Luggage,
  Map as MapIcon,
  MapPinned,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router";

import type { SavedPlace } from "../../api/client";
import { useDeletePlace, useMe, usePlaces, useUpdatePlace } from "../../api/hooks";
import { Button } from "../../components/Button";
import { InfoTip } from "../../components/InfoTip";
import { CategoryBadge } from "../../components/CategoryIcon";
import { Fold } from "../../components/Fold";
import { MapView } from "../../components/MapView";
import { PlaceCard } from "../../components/place/PlaceCard";
import { savedCard, type MapPoint } from "../../lib/cards";
import { useI18n } from "../../i18n/context";
import {
  cityKey,
  groupByCity,
  groupByCountry,
  type CityGroup,
  type CountryGroup,
} from "../../lib/grouping";
import { groupByKind, type Kind } from "../../lib/kinds";
import { nameOf, whyOf } from "../../lib/localize";
import { flag } from "../../lib/places";
import { listTitle } from "../../lib/listTitle";
import { kindNamed, placeMatches } from "../../lib/search";
import { useGoogleEnabled, useInLists, type LinkedList } from "../../api/google";
import { SignInPanel } from "../account/AccountSheet";
import { GoogleLists } from "../google/GoogleLists";
import { KindChips } from "./KindChips";
import { SaveToGoogleButton } from "../google/SaveToGoogle";
import { PlaceSummary } from "../notes/PlaceSummary";
import { GuidedAdd } from "../guided/GuidedAdd";
import { AddPlaceSheet } from "./AddPlace";
import { InListsLine } from "../google/InListsLine";
import { NoteMark } from "../google/NoteMark";
import { categoryLabel } from "../../lib/categories";
import { useKindOf } from "./useKindOf";
import { QueryFeedback } from "../../components/QueryFeedback";
import { Sheet } from "../../components/Sheet";
import { LibraryCards } from "./LibraryCards";

export function ListsPage() {
  const { t, lang } = useI18n();
  const places = usePlaces();
  const guest = useMe().data?.guest ?? false;
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const city = params.get("city") ?? "";
  const requestedView = params.get("view");
  const view = requestedView === "map" || requestedView === "cards" ? requestedView : "grouped";
  const [detail, setDetail] = useState<string | null>(null);
  const [googleOpen, setGoogleOpen] = useState(false);
  const [picked, setPicked] = useState<string | null>(null);
  // A place just added by hand: its sections open and it is scrolled to, lit for a moment.
  const [reveal, setReveal] = useState<string | null>(null);
  const [lit, setLit] = useState<string | null>(null);
  const all = useMemo(() => places.data ?? [], [places.data]);
  const cities = useMemo(
    () => groupByCity(all, t.lists.unknownCity, lang),
    [all, t.lists.unknownCity, lang],
  );
  // Places by kind as the user's own Google Maps lists divide them ("יוגורט").
  const kindOf = useKindOf();
  const groups = useMemo(() => groupByKind(all, kindOf), [all, kindOf]);
  const kinds = groups.map((g) => g.kind);
  // Searching a kind's name ("שווקים", "יוגורט") filters by it, and its chip lights up.
  const named = kindNamed(q, kinds);
  const kind = named ?? kinds.find((k) => k.key === picked) ?? null;
  const visible = useMemo(
    () =>
      all.filter(
        (p) =>
          (!kind || kindOf(p).key === kind.key) &&
          (named || placeMatches(p, q, lang)) &&
          (!city ||
            (cityKey(p) ?? `${p.country_code ?? ""}|${t.lists.unknownCity.toLowerCase()}`) ===
              city),
      ),
    [all, kind, kindOf, named, q, lang, city, t.lists.unknownCity],
  );
  const countries = useMemo(
    () =>
      groupByCountry(groupByCity(visible, t.lists.unknownCity, lang), lang, t.lists.unknownCountry),
    [visible, lang, t],
  );
  const points: MapPoint[] = useMemo(
    () =>
      visible.flatMap((p) =>
        p.lat != null && p.lon != null
          ? [{ ...savedCard(p, lang), id: p.id, lat: p.lat, lon: p.lon }]
          : [],
      ),
    [visible, lang],
  );
  const selected = all.find((p) => p.id === detail);
  const filter = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  };
  const search = (value: string) => filter("q", value);
  // ?add=<name> opens adding a place by hand, with that name looked for (from the top bar).
  const adding = params.get("add");
  const addPlace = (
    <AddPlaceSheet
      open={adding !== null}
      initial={adding ?? ""}
      onClose={(saved) => {
        // A filter or a search could hide the place just added: they make way for it.
        const next = new URLSearchParams(params);
        next.delete("add");
        if (saved) {
          next.delete("q");
          next.delete("city");
        }
        setParams(next, { replace: true });
        if (saved) {
          setPicked(null);
          setReveal(saved);
          setLit(saved);
          setDetail(saved);
        }
      }}
    />
  );
  const startAdding = () => {
    const next = new URLSearchParams(params);
    next.set("add", "");
    setParams(next, { replace: true });
  };
  const pick = (c: string | null) => {
    if (named) search("");
    setPicked(c);
  };

  useEffect(() => {
    if (!lit) return;
    document
      .getElementById(`place-${lit}`)
      ?.scrollIntoView({ behavior: "smooth", block: "center" });
    const off = setTimeout(() => setLit(null), 2500);
    return () => clearTimeout(off);
  }, [lit, all]);

  if (places.isLoading) return <QueryFeedback />;
  if (places.isError && !places.data)
    return <QueryFeedback onRetry={() => void places.refetch()} />;
  if (all.length === 0) {
    return (
      <div className="mx-auto max-w-sm pt-24 text-center">
        <MapPinned className="mx-auto size-12 text-tertiary" strokeWidth={1.4} aria-hidden />
        <h1 className="mt-4 text-[22px] font-semibold">{t.lists.emptyTitle}</h1>
        <p className="mt-2 text-secondary">{t.lists.emptyBody}</p>
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          <Link
            to="/"
            className="inline-flex h-12 items-center rounded-full bg-action px-6 font-medium text-action-ink"
          >
            {t.lists.emptyAction}
          </Link>
          <Button
            size="lg"
            variant="secondary"
            icon={<Plus className="size-5" aria-hidden />}
            onClick={startAdding}
          >
            {t.addPlace.button}
          </Button>
        </div>
        {addPlace}
      </div>
    );
  }

  // The collection comes first. Google Maps tools are secondary and disclose on demand.
  return (
    <div className="mx-auto max-w-6xl space-y-6 pt-6 pb-10 sm:pt-8">
      <header className="@container trip-banner rounded-[26px] px-5 py-6 text-ink sm:px-8 sm:py-7">
        <div className="grid items-center gap-5 @min-[35rem]:grid-cols-[minmax(0,1fr)_auto]">
          <div className="min-w-0 max-w-2xl text-center @min-[35rem]:text-start">
            <p className="mb-2 text-[12px] font-bold tracking-widest uppercase text-accent">
              {t.experience.libraryEyebrow}
            </p>
            <h1 className="!font-sans text-balance text-[30px] font-bold leading-tight tracking-tight @min-[42rem]:text-[40px]">
              {t.experience.libraryTitle}
            </h1>
            <p className="mt-2 hidden max-w-xl text-[16px] leading-relaxed text-secondary @min-[42rem]:block">
              {t.experience.libraryBody}
            </p>
            <p className="mt-2 flex flex-wrap items-center justify-center @min-[35rem]:justify-start gap-x-5 gap-y-1 text-[14px] font-semibold text-secondary">
              <span>{t.lists.count(all.length)}</span>
              <span>{t.experience.cities(cities.length)}</span>
            </p>
          </div>
          <div className="grid w-full grid-cols-2 gap-2 @min-[35rem]:w-[17rem] @min-[42rem]:w-[19rem]">
            <Link
              to="/trips/new"
              className="inline-flex min-h-11 items-center justify-center gap-1.5 rounded-full bg-accent px-2 py-2 text-sm @min-[35rem]:text-[15px] font-bold text-accent-ink hover:brightness-105"
            >
              <Luggage className="size-4 shrink-0" aria-hidden />
              {t.experience.makeTrip}
            </Link>
            <button
              type="button"
              onClick={startAdding}
              className="inline-flex min-h-11 items-center justify-center gap-1.5 rounded-full border border-accent/50 text-accent px-2 py-2 text-sm @min-[35rem]:text-[15px] font-bold hover:bg-surface"
            >
              <Plus className="size-4 shrink-0" aria-hidden />
              {t.addPlace.button}
            </button>
          </div>
        </div>
      </header>
      <section className="space-y-4" aria-label={t.experience.viewLabel}>
        <div className="flex items-center gap-2 sm:gap-3">
          <label className="flex h-12 min-w-0 flex-1 items-center gap-2 rounded-2xl bg-surface px-4 ring-1 ring-hairline focus-within:ring-2 focus-within:ring-accent/40">
            <Search className="size-4 shrink-0 text-tertiary" aria-hidden />
            <input
              type="search"
              value={q}
              onChange={(e) => search(e.target.value)}
              aria-label={t.lists.search}
              placeholder={t.lists.search}
              className="min-w-0 flex-1 bg-transparent text-[16px] outline-none placeholder:text-tertiary [&::-webkit-search-cancel-button]:hidden"
            />
            {q && (
              <button
                type="button"
                onClick={() => search("")}
                aria-label={t.lists.clear}
                className="grid size-7 place-items-center rounded-full text-secondary hover:bg-soft"
              >
                <X className="size-4" aria-hidden />
              </button>
            )}
          </label>
          <div className="relative min-w-0 max-w-[45%] sm:max-w-64">
            <select
              aria-label={t.experience.cityLabel}
              value={city}
              onChange={(e) => filter("city", e.target.value)}
              className="city-picker h-12 w-full min-w-28 cursor-pointer appearance-none truncate rounded-2xl bg-surface ps-3 pe-9 text-start text-[15px] font-semibold text-ink ring-1 ring-hairline hover:ring-brand"
            >
              <option value="">{t.experience.allCities}</option>
              {cities.map((group) => (
                <option key={group.key} value={group.key}>
                  {[group.city, flag(group.countryCode), group.places.length]
                    .filter(Boolean)
                    .join(" · ")}
                </option>
              ))}
            </select>
            <ChevronDown
              aria-hidden
              className="pointer-events-none absolute end-3 top-1/2 size-4 -translate-y-1/2 text-secondary"
            />
          </div>
        </div>
        {kinds.length > 1 && (
          <div className="flex items-start gap-1">
            <KindChips
              kinds={kinds}
              count={(key) => groups.find((g) => g.kind.key === key)?.places.length ?? 0}
              selected={kind?.key ?? null}
              onPick={pick}
            />
            <span className="pt-2">
              <InfoTip about={t.lists.kindsTitle}>{t.lists.pickToSave}</InfoTip>
            </span>
          </div>
        )}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline pb-4">
          <div
            className="inline-flex rounded-full border border-hairline bg-surface p-1"
            role="group"
            aria-label={t.experience.viewLabel}
          >
            {(
              [
                { key: "grouped", label: t.experience.grouped, icon: ListIcon },
                { key: "map", label: t.experience.map, icon: MapIcon },
                { key: "cards", label: t.experience.cards, icon: LayoutGrid },
              ] as const
            ).map(({ key, label, icon: Icon }) => (
              <button
                key={key}
                type="button"
                aria-pressed={view === key}
                onClick={() => filter("view", key)}
                className={clsx(
                  "inline-flex min-h-11 items-center gap-1.5 rounded-full px-2.5 text-[14px] font-semibold transition-colors sm:px-4",
                  view === key ? "bg-accent text-accent-ink" : "text-secondary hover:bg-soft",
                )}
              >
                <Icon className="hidden size-4 min-[440px]:block" aria-hidden />
                {label}
              </button>
            ))}
          </div>
          <p aria-live="polite" className="ms-auto text-[14px] font-semibold text-secondary">
            <span className="sm:hidden">{t.recent.places(visible.length)}</span>
            <span className="hidden sm:inline">{t.experience.resultCount(visible.length)}</span>
          </p>
        </div>
      </section>
      {addPlace}
      <div className="min-w-0 space-y-8">
        {guest && (
          <div className="rounded-3xl bg-accent-soft p-6">
            <SignInPanel onSignedIn={() => undefined} message={t.account.guestPrompt} />
          </div>
        )}
        {q && !named && (
          <p className="px-1 text-[15px] text-secondary">
            {countries.length ? t.lists.results(q) : t.lists.noResults}
          </p>
        )}
        {kind && kind.key !== "other" && (
          <KindSummary
            kind={kind}
            places={groups.find((g) => g.kind.key === kind.key)?.places ?? []}
          />
        )}
        {visible.length === 0 && (
          <div className="rounded-3xl border border-dashed border-hairline py-14 text-center">
            <Search className="mx-auto mb-3 size-8 text-secondary" aria-hidden />
            <p className="mb-4 text-secondary">{t.experience.filteredEmpty}</p>
            <Button
              variant="secondary"
              onClick={() => {
                setPicked(null);
                const next = new URLSearchParams(params);
                next.delete("q");
                next.delete("city");
                setParams(next, { replace: true });
              }}
            >
              {t.experience.clearFilters}
            </Button>
          </div>
        )}
        {view === "cards" && <LibraryCards places={visible} onOpen={setDetail} />}
        {view === "map" &&
          (points.length > 0 ? (
            <MapView
              points={points}
              className="!h-[65dvh] min-h-96"
              renderCard={(point, close) => (
                <PlaceCard
                  place={point}
                  onClose={close}
                  action={
                    <Button onClick={() => setDetail(point.id)}>{t.experience.details}</Button>
                  }
                />
              )}
            />
          ) : (
            visible.length > 0 && (
              <p className="rounded-3xl bg-soft p-8 text-center text-secondary">
                {t.experience.noPins}
              </p>
            )
          ))}
        {view === "grouped" &&
          countries.map((country) => (
            // Keyed by the search too: a new search opens every section it found something in.
            <CountrySection
              key={`${country.key}|${q}|${reveal}`}
              country={country}
              open={!!q}
              reveal={reveal}
              lit={lit}
            />
          ))}
      </div>
      <aside className="rounded-3xl border border-hairline bg-surface px-5 py-3 sm:px-6">
        <details
          className="google-tools"
          onToggle={(event) => setGoogleOpen(event.currentTarget.open)}
        >
          <summary className="cursor-pointer py-2 text-[17px] font-bold text-accent">
            {t.experience.googleTitle}
            <span className="mt-1 block text-[14px] font-normal text-secondary">
              {t.experience.googleBody}
            </span>
          </summary>
          {googleOpen && (
            <div className="border-t border-hairline pt-5 pb-3">
              <GoogleLists />
            </div>
          )}
        </details>
      </aside>
      <Sheet
        open={!!selected}
        onClose={() => setDetail(null)}
        title={selected ? nameOf(selected, lang) : ""}
        closeLabel={t.place.close}
      >
        {selected && (
          <ul>
            <SavedRow place={selected} lit={false} />
          </ul>
        )}
      </Sheet>
    </div>
  );
}

/** The kind of place picked, over the places below: how many, from every city, how many
 * are in Google Maps, and all of them a tap from one Google Maps list ("Other" is no kind
 * of its own, so it gets none). */
function KindSummary({ kind, places }: { kind: Kind; places: SavedPlace[] }) {
  const { t } = useI18n();
  const done = places.filter((p) => p.in_google).length;
  return (
    <section className="space-y-3 rounded-3xl bg-soft p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 className="flex items-center gap-2 text-[25px] font-semibold">
          <span aria-hidden>{kind.emoji}</span>
          {kind.label}
        </h2>
        <span className="text-[13px] text-secondary">{t.lists.kindMeta(places.length, done)}</span>
      </div>
      <SaveToGoogleButton
        ids={places.map((p) => p.id)}
        variant={saveVariant(done, places.length)}
      />
    </section>
  );
}

/** One kind of place in a city, as a Google Maps list of its own. Its button is outlined
 * while something is left to save (the city's button above is the one that stands out),
 * and only a quiet link once all of it is in Google Maps. A city of one kind has the
 * city's button alone. */
function KindSave({ places, name }: { places: SavedPlace[]; name: string }) {
  const { t } = useI18n();
  const done = places.filter((p) => p.in_google).length;
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 px-1">
      <SaveToGoogleButton
        ids={places.map((p) => p.id)}
        variant={done < places.length ? "secondary" : "quiet"}
        name={name}
      />
      <span className="text-[13px] text-secondary">{t.lists.inGoogle(done, places.length)}</span>
    </div>
  );
}

/** A kind the user keeps a Google Maps list of: that list, linked (it opens it), and how
 * many of the kind's places here are in it; those that are not, a tap from going into
 * it. Not a new list to save: the user has theirs. */
function InList({ list, places }: { list: LinkedList["list"]; places: SavedPlace[] }) {
  const { t, lang } = useI18n();
  const inLists = useInLists();
  const missing = places.filter((p) => !inLists(p.id)?.lists.some((l) => l.id === list.id));
  const title = listTitle(list, lang);
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 px-1">
      <a
        href={list.url ?? undefined}
        target="_blank"
        rel="noreferrer"
        className="inline-flex h-9 items-center gap-1.5 rounded-full bg-accent-soft px-3.5 text-[14px] font-semibold text-accent"
      >
        <Link2 className="size-4" aria-hidden />
        {t.lists.linkedTo(title)}
      </a>
      <span className="text-[13px] text-secondary">
        {t.lists.inList(places.length - missing.length, places.length)}
      </span>
      {missing.length > 0 && (
        <SaveToGoogleButton
          ids={missing.map((p) => p.id)}
          into={list.title}
          variant="quiet"
          label={t.lists.addMissing(missing.length)}
        />
      )}
    </div>
  );
}

/** The save button stands out while something is left to save; once all of it is in
 * Google Maps, it steps back, so it isn't pressed for nothing. */
const saveVariant = (done: number, total: number) => (done < total ? "primary" : "secondary");

/** A country, big, with its cities inside. */
function CountrySection({
  country,
  open,
  reveal,
  lit,
}: {
  country: CountryGroup;
  open: boolean;
  reveal: string | null;
  lit: string | null;
}) {
  const { t } = useI18n();
  return (
    <Fold
      defaultOpen
      summary={
        <div className="flex flex-wrap items-baseline justify-between gap-x-4">
          <h2 className="flex items-center gap-3 text-[34px] font-semibold leading-tight">
            {flag(country.code) && <span aria-hidden>{flag(country.code)}</span>}
            {country.name}
          </h2>
          <span className="text-[14px] text-secondary">
            {t.lists.countryCount(country.count, country.cities.length)}
          </span>
        </div>
      }
    >
      <div className="space-y-2 border-s-2 border-hairline ps-4 sm:ps-5">
        {country.cities.map((group) => (
          <CitySection
            key={group.key}
            group={group}
            open={open || group.places.some((p) => p.id === reveal)}
            lit={lit}
          />
        ))}
      </div>
    </Fold>
  );
}

function CitySection({
  group,
  open,
  lit,
}: {
  group: CityGroup;
  open: boolean;
  lit: string | null;
}) {
  const { t, lang } = useI18n();
  const update = useUpdatePlace();
  const [showMap, setShowMap] = useState(false);
  const [guided, setGuided] = useState(false);
  const google = useGoogleEnabled();
  const done = group.places.filter((p) => p.in_google).length;
  const pending = group.places.filter((p) => !p.in_google);
  const kindOf = useKindOf();
  const kinds = groupByKind(group.places, kindOf);

  const points: MapPoint[] = group.places.flatMap((p) =>
    p.lat != null && p.lon != null
      ? [{ ...savedCard(p, lang), id: p.id, lat: p.lat, lon: p.lon }]
      : [],
  );

  return (
    <Fold
      defaultOpen={open}
      summary={
        <div className="flex flex-wrap items-baseline justify-between gap-x-4">
          <h3 className="text-[25px] font-semibold">{group.city}</h3>
          <span className="text-[13px] text-secondary">
            {t.lists.inGoogle(done, group.places.length)}
          </span>
        </div>
      }
    >
      <div className="flex flex-wrap gap-2 px-1">
        {google ? (
          <SaveToGoogleButton
            ids={group.places.map((p) => p.id)}
            variant={saveVariant(done, group.places.length)}
          />
        ) : (
          pending.length > 0 && (
            <Button
              icon={<MapPinned className="size-4" aria-hidden />}
              onClick={() => setGuided(true)}
            >
              {t.lists.addCity}
            </Button>
          )
        )}
        {points.length > 0 && (
          <Button
            variant="secondary"
            icon={<MapIcon className="size-4" aria-hidden />}
            onClick={() => setShowMap((v) => !v)}
          >
            {showMap ? t.lists.hideMap : t.lists.showMap}
          </Button>
        )}
      </div>
      {showMap && (
        <MapView
          points={points}
          renderCard={(point, close) => <PlaceCard place={point} onClose={close} />}
        />
      )}

      {kinds.map(({ kind, places }) => (
        <Fold
          key={kind.key}
          defaultOpen={open}
          className="rounded-3xl bg-soft px-3 py-1"
          summary={
            <h4 className="flex items-center gap-2.5 text-[19px] font-semibold">
              <CategoryBadge category={kind.category} emoji={kind.emoji} size="sm" />
              {kind.label}
              <span className="font-normal text-secondary">{places.length}</span>
            </h4>
          }
        >
          {kind.list ? (
            <InList list={kind.list} places={places} />
          ) : (
            kinds.length > 1 && (
              <KindSave places={places} name={t.lists.saveKind(kind.label, group.city)} />
            )
          )}
          <ul className="space-y-3 pb-3">
            {places.map((place) => (
              <SavedRow key={place.id} place={place} lit={place.id === lit} />
            ))}
          </ul>
        </Fold>
      ))}

      <GuidedAdd
        open={guided}
        onClose={() => setGuided(false)}
        items={pending.map((p) => ({
          key: p.id,
          name: nameOf(p, lang),
          place: categoryLabel(t.categories, p.category),
          why: whyOf(p, lang),
          mapsUrl: p.maps_url,
        }))}
        onAdded={(item) => update.mutateAsync({ id: item.key, in_google: true })}
      />
    </Fold>
  );
}

/** A saved place in My lists: its whole card, always, as Google Maps shows a place (its
 * details come as it is seen), with why it was saved and where from, a quiet mark where
 * its Google Maps list has no note for it, whether it is in Google Maps, and removing it. */
function SavedRow({ place, lit }: { place: SavedPlace; lit: boolean }) {
  const { t, lang } = useI18n();
  const update = useUpdatePlace();
  const remove = useDeletePlace();
  // Removing a place can't be undone (its why, its videos): the first tap asks, the
  // second removes, and the question goes away by itself if no second tap comes.
  const [confirming, setConfirming] = useState(false);
  useEffect(() => {
    if (!confirming) return;
    const off = setTimeout(() => setConfirming(false), 4000);
    return () => clearTimeout(off);
  }, [confirming]);
  return (
    <li
      id={`place-${place.id}`}
      className={clsx("scroll-mt-24 rounded-3xl transition-shadow", lit && "ring-2 ring-accent")}
    >
      <PlaceCard
        listed
        place={savedCard(place, lang)}
        status={<NoteMark placeId={place.id} />}
        filed={<InListsLine placeId={place.id} />}
        note={<PlaceSummary place={place} />}
        tools={
          <>
            <button
              type="button"
              aria-pressed={place.in_google}
              aria-label={t.lists.markDone}
              title={t.lists.markDone}
              onClick={() => update.mutate({ id: place.id, in_google: !place.in_google })}
              className={clsx(
                "grid size-9 place-items-center rounded-full transition-colors",
                place.in_google ? "bg-success text-surface" : "bg-fill text-secondary",
              )}
            >
              <Check className="size-4" strokeWidth={3} aria-hidden />
            </button>
            <button
              type="button"
              aria-label={confirming ? t.lists.removeConfirm : t.lists.remove}
              title={confirming ? t.lists.removeConfirm : t.lists.remove}
              disabled={remove.isPending}
              onClick={() => (confirming ? remove.mutate(place.id) : setConfirming(true))}
              className={clsx(
                "inline-flex h-9 items-center gap-1.5 rounded-full text-[14px] font-semibold transition-colors",
                confirming
                  ? "bg-pin px-3 text-surface"
                  : "w-9 justify-center text-tertiary hover:text-pin",
              )}
            >
              <Trash2 className="size-4" aria-hidden />
              {confirming && t.lists.removeConfirm}
            </button>
          </>
        }
      />
    </li>
  );
}
