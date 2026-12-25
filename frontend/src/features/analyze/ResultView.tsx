import {
  BadgeDollarSign,
  Bookmark,
  BookmarkCheck,
  Download,
  ExternalLink,
  MapPinned,
} from "lucide-react";
import { useMemo, useState } from "react";

import type { Job, ResolvedPlace } from "../../api/client";
import { usePlaces, useSavePlaces, useUpdatePlace } from "../../api/hooks";
import { Button, LinkButton } from "../../components/Button";
import { Group } from "../../components/Group";
import { MapView } from "../../components/MapView";
import { PlaceCard } from "../../components/place/PlaceCard";
import { PlaceRow } from "../../components/PlaceRow";
import { useGoogleEnabled } from "../../api/google";
import { useI18n } from "../../i18n/context";
import { clock } from "../../lib/links";
import { resolvedCard, type MapPoint } from "../../lib/cards";
import { cityName } from "../../lib/localize";
import { toNewPlace } from "../../lib/places";
import { SaveToGoogleButton } from "../google/SaveToGoogle";
import { GuidedAdd, type GuidedItem } from "../guided/GuidedAdd";
import { categoryLabel } from "../../lib/categories";
import { AnalysisNotice } from "./AnalysisNotice";

const key = (name: string, city?: string | null, address?: string | null) =>
  [name, city, address].map((part) => part?.trim().toLowerCase() ?? "").join("|");

export function ResultView({ job }: { job: Job }) {
  const { t, lang } = useI18n();
  const result = job.result!;
  const places = result.places;
  // Still running: more places may come and a guess from the description may go, so the
  // actions on the whole list wait for the final one.
  const live = !result.complete;
  const saved = usePlaces();
  const save = useSavePlaces();
  const update = useUpdatePlace();
  const [guided, setGuided] = useState(false);
  const google = useGoogleEnabled();
  // Out to Google Maps: the places are saved here first, so Google's ids land on them.
  const saveAll = async () =>
    (await save.mutateAsync(places.map((p) => toNewPlace(p, job.url, job.options.language)))).map(
      (p) => p.id,
    );

  const savedKeys = useMemo(
    () => new Set((saved.data ?? []).map((p) => key(p.name, p.city, p.address))),
    [saved.data],
  );
  const allSaved = places.length > 0 && places.every((p) => savedKeys.has(key(p.name, p.city, toNewPlace(p, job.url).address)));
  const city = places.find((p) => p.city_local || p.city);

  const points: MapPoint[] = useMemo(
    () =>
      places.flatMap((p, i) =>
        p.geo
          ? [
              {
                ...resolvedCard(p, job.url, lang),
                id: String(i),
                lat: p.geo.lat,
                lon: p.geo.lon,
                flagged: p.needs_review && p.review_reason !== "approximate",
                approximate: p.geo.approximate,
              },
            ]
          : [],
      ),
    [places, job.url, lang],
  );
  const focus = (id: string | null) => {
    if (id)
      document
        .getElementById(`place-${id}`)
        ?.scrollIntoView({ behavior: "smooth", block: "center" });
  };

  const saveOne = (place: ResolvedPlace) =>
    save.mutateAsync([toNewPlace(place, job.url, job.options.language)]);
  const guidedItems: GuidedItem[] = places.map((p, i) => ({
    key: String(i),
    name: p.name,
    place: [categoryLabel(t.categories, p.category), p.address_hint, cityName(p, lang)].filter(Boolean).join(", "),
    why: p.why,
    mapsUrl: p.maps_url,
  }));

  if (places.length === 0) {
    return (
      <div className="space-y-3">
        <AnalysisNotice warnings={result.warnings} complete={result.complete} />
        <p className="rounded-2xl bg-surface p-5 text-secondary">{t.result.none}</p>
      </div>
    );
  }

  return (
    // Desktop: the list and the map side by side, like an itinerary. Phone: map on top.
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] lg:items-start">
      <div className="lg:sticky lg:top-24 lg:order-2">
        <MapView
          points={points}
          onActiveChange={focus}
          renderCard={(point, close) => <PlaceCard place={point} onClose={close} />}
          className="lg:h-[calc(100dvh-8rem)] sm:h-96"
        />
      </div>
      <div className="space-y-6 lg:order-1">
        <AnalysisNotice warnings={result.warnings} complete={result.complete} />
        <header className="px-1">
          <p className="text-[15px] text-secondary">
            {t.result.count(places.length)}
            {city ? `, ${cityName(city, lang)}` : ""}
          </p>
          {result.summary && (
            <h2 className="mt-1 text-[32px] font-semibold leading-tight">{result.summary}</h2>
          )}
          {result.post.sponsored && (
            <p
              className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-warning-soft px-3 py-1 text-[13px] font-semibold"
              title={t.evidence.sponsoredHint}
            >
              <BadgeDollarSign className="size-4 text-warning" aria-hidden />
              {t.evidence.sponsored}
              <span className="font-normal text-secondary">{t.evidence.sponsoredHint}</span>
            </p>
          )}
        </header>

        <div className="grid gap-2 sm:flex">
          {google ? (
            <SaveToGoogleButton size="lg" disabled={live} prepare={saveAll} />
          ) : (
            <Button
              size="lg"
              disabled={live}
              icon={<MapPinned className="size-5" aria-hidden />}
              onClick={() => setGuided(true)}
            >
              {t.result.addToGoogle}
            </Button>
          )}
          <Button
            size="lg"
            variant="secondary"
            done={allSaved}
            disabled={live || save.isPending}
            icon={
              allSaved ? (
                <BookmarkCheck className="size-5" aria-hidden />
              ) : (
                <Bookmark className="size-5" aria-hidden />
              )
            }
            onClick={() =>
              save.mutate(places.map((p) => toNewPlace(p, job.url, job.options.language)))
            }
          >
            {allSaved ? t.result.savedAll : t.result.saveAll}
          </Button>
        </div>

        <Group>
          {places.map((place, i) => {
            const isSaved = savedKeys.has(key(place.name, place.city, toNewPlace(place, job.url).address));
            return (
              <PlaceRow
                key={`${place.name}-${i}`}
                data={{
                  id: String(i),
                  name: place.name,
                  category: place.category,
                  place: place.address_hint || place.venue || cityName(place, lang),
                  why: place.why,
                  review: place.needs_review ? (place.review_reason ?? "check") : null,
                  webSource: place.web_source,
                  videos: [job.url],
                  quote: place.quote,
                  moment:
                    place.timestamp != null
                      ? {
                          label: t.evidence.at(clock(place.timestamp)),
                          at: place.timestamp,
                          video: job.url,
                        }
                      : null,
                }}
                actions={
                  <>
                    <LinkButton
                      href={place.maps_url}
                      icon={<ExternalLink className="size-4" aria-hidden />}
                    >
                      {t.result.openInMaps}
                    </LinkButton>
                    <Button
                      variant="plain"
                      done={isSaved}
                      onClick={() => saveOne(place)}
                      icon={
                        isSaved ? (
                          <BookmarkCheck className="size-4" aria-hidden />
                        ) : (
                          <Bookmark className="size-4" aria-hidden />
                        )
                      }
                    >
                      {isSaved ? t.result.saved : t.result.save}
                    </Button>
                  </>
                }
              />
            );
          })}
        </Group>

        <footer className="flex flex-wrap items-center justify-between gap-3 px-1 text-[13px] text-secondary">
          <span>
            {result.cached
              ? t.result.fromCache
              : result.usage?.cost_usd
                ? t.result.cost(`$${result.usage.cost_usd.toFixed(3)}`)
                : null}
          </span>
          <span className="inline-flex items-center gap-3">
            <Download className="size-3.5" aria-hidden />
            {t.result.export}
            {(["kml", "csv", "geojson"] as const).map((format) => (
              <a
                key={format}
                className="font-medium text-action"
                href={`/api/jobs/${job.id}/export?format=${format}`}
              >
                {format.toUpperCase()}
              </a>
            ))}
          </span>
        </footer>
      </div>

      <GuidedAdd
        open={guided}
        items={guidedItems}
        onClose={() => setGuided(false)}
        onAdded={async (item) => {
          const [stored] = await saveOne(places[Number(item.key)]);
          if (stored) await update.mutateAsync({ id: stored.id, in_google: true });
        }}
      />
    </div>
  );
}
