import { clsx } from "clsx";
import {
  CalendarCheck,
  ChevronLeft,
  ChevronRight,
  Globe,
  MapPin,
  Navigation,
  Phone,
  X,
} from "lucide-react";
import { useRef, useState, type ReactNode } from "react";

import { usePlaceAbout, usePlaceDetails } from "../../api/places";
import { useI18n } from "../../i18n/context";
import type { CardPlace } from "../../lib/cards";
import { categoryEmoji, categoryLabel } from "../../lib/categories";
import { clock } from "../../lib/links";
import { useSeen } from "../../lib/useSeen";
import { Skeleton } from "../Skeleton";
import { WatchButton } from "../VideoPlayer";
import { Hours } from "./Hours";
import { Mentions } from "./Mentions";
import { Rating } from "./Rating";

export interface Pager {
  index: number;
  count: number;
  onMove: (index: number) => void;
}

const link =
  "inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full px-3.5 text-[14px] font-semibold ring-1 ring-hairline hover:bg-soft";

/** A listed card's kept details older than this are asked again when it is seen. */
const FRESH_DAYS = 3;
const DAY_SECONDS = 24 * 60 * 60;

/** A place at a glance, like its card in Google Maps: photo, rating, open now and the
 * week's hours, address, phone and website, a table to book, and, for a place from a
 * video, what the video said and the video itself. As Google Maps does, the card stands
 * whole from the first frame: what is known shows at once (a saved place keeps its rating
 * and hours), what is on its way holds its place in the size it will have, and the photo
 * fades in over the kind's emoji. The map's details come first; what the place is, from
 * Wikipedia, after them. */
export function PlaceCard({
  place,
  onClose,
  action,
  pager,
  inline = false,
  listed = false,
  status,
  filed,
  note,
  tools,
}: {
  place: CardPlace;
  /** Closing it; a card with none stays (a place in My lists). */
  onClose?: () => void;
  /** The card's main action, e.g. adding the place to a trip. */
  action?: ReactNode;
  /** "3 of 20" with arrows, when the card steps through results. */
  pager?: Pager;
  /** Opened in a list, in its flow (not floating over a map): no height of its own. */
  inline?: boolean;
  /** A saved place in My lists, always shown, in the list's flow. Its details are asked
   * for once it is seen, and only when what was kept of them is days old: shown always,
   * cards would otherwise ask for every place, when Google's terms allow no fetching
   * ahead and every request counts against the key's quota. No summary of what it is:
   * why it was saved is its card's word. */
  listed?: boolean;
  /** A quiet mark beside its name. */
  status?: ReactNode;
  /** Under its name: where it is filed (the user's lists it is in). */
  filed?: ReactNode;
  /** In place of why it was saved, the video's words and the video. */
  note?: ReactNode;
  /** After its actions: what is done with it where it is shown. */
  tools?: ReactNode;
}) {
  const { t, lang, dir } = useI18n();
  const ref = useRef<HTMLElement>(null);
  const seen = useSeen(ref);
  const [now] = useState(() => Date.now() / 1000);
  const fresh = place.checkedAt != null && now - place.checkedAt < FRESH_DAYS * DAY_SECONDS;
  const details = usePlaceDetails(place.details, lang, !listed || (seen && !fresh));
  const d = details.data;
  const about = usePlaceAbout(listed ? undefined : d, lang);
  const loading = details.isLoading;
  const summary = listed ? null : (d?.summary ?? about.data?.summary);
  const summaryUrl = d?.summary ? d.summary_url : about.data?.summary_url;
  const photo = d?.photo ?? about.data?.photo;
  const hours = d?.hours ?? place.hours;
  const rating = d?.rating ?? place.rating;
  const address = d?.address ?? place.address ?? place.city;
  const phone = d?.phone ?? place.phone;
  const phoneShown = d?.phone_display ?? place.phoneDisplay ?? phone;
  const website = d?.website ?? place.website;
  const reservable = d?.reservable ?? place.reservable;
  const source = d?.source ?? place.keptFrom;
  const Back = dir === "rtl" ? ChevronRight : ChevronLeft;
  const Forward = dir === "rtl" ? ChevronLeft : ChevronRight;

  return (
    <article
      ref={ref}
      aria-label={place.name}
      aria-busy={loading}
      className={clsx(
        "rounded-3xl bg-surface p-4 text-[15px] ring-1 ring-hairline",
        inline || listed
          ? "shadow-[var(--shadow-card)]"
          : "max-h-[62dvh] overflow-y-auto shadow-[0_18px_40px_-18px_rgb(31_42_29_/_0.45)]",
      )}
    >
      <header className="flex gap-3">
        <Thumb photo={photo?.url} emoji={categoryEmoji(place.category)} />
        <div className="min-w-0 flex-1">
          <div className="flex items-start gap-2">
            <h3 className="min-w-0 text-[20px] font-semibold leading-tight">
              <bdi>{d?.name && !place.saved ? d.name : place.name}</bdi>
            </h3>
            {status}
            <span className="flex-1" />
            {onClose && (
              <button
                type="button"
                onClick={onClose}
                aria-label={t.place.close}
                className="-me-1 -mt-1 grid size-8 shrink-0 place-items-center rounded-full bg-soft text-secondary hover:text-ink"
              >
                <X className="size-4" aria-hidden />
              </button>
            )}
          </div>
          <p className="mt-1 flex flex-wrap items-center gap-x-1.5 text-[14px] text-secondary">
            <span>{d?.kind ?? categoryLabel(t.categories, place.category)}</span>
            {rating ? <span aria-hidden>·</span> : null}
            {rating || !loading ? (
              <Rating
                rating={rating}
                count={d?.rating_count ?? place.ratingCount}
                price={d?.price_level ?? place.priceLevel}
                range={d?.price_range}
              />
            ) : (
              <Skeleton className="h-3.5 w-28" />
            )}
          </p>
          {filed}
          {place.saved && !listed && (
            <p className="mt-1.5 inline-flex rounded-full bg-accent-soft px-2.5 py-0.5 text-[12px] font-semibold text-accent">
              {t.place.saved}
            </p>
          )}
        </div>
      </header>

      {summary ? (
        // What it is, as Wanderlog leads with: Google's summary, or Wikipedia's.
        <p className="mt-3 leading-relaxed">
          <bdi>{summary}</bdi>
          {summaryUrl && (
            <>
              {" "}
              <a
                href={summaryUrl}
                target="_blank"
                rel="noreferrer"
                className="text-[13px] font-semibold text-accent hover:underline"
              >
                {t.place.wikipedia}
              </a>
            </>
          )}
        </p>
      ) : (
        about.isLoading && (
          <div className="mt-3 space-y-2 py-1">
            <Skeleton className="h-3.5 w-full" />
            <Skeleton className="h-3.5 w-2/3" />
          </div>
        )
      )}

      {note ? (
        <section className="mt-3 rounded-2xl bg-soft px-3.5 py-3">{note}</section>
      ) : (
        (place.why || place.quote || place.video) && (
          <section className="mt-3 space-y-1.5 rounded-2xl bg-soft px-3.5 py-3">
            {place.why && (
              <p className="leading-snug">
                <bdi>{place.why}</bdi>
              </p>
            )}
            {place.quote && (
              <q className="block text-[14px] text-secondary">
                <bdi>{place.quote}</bdi>
              </q>
            )}
            {place.video && (
              <WatchButton
                url={place.video.url}
                at={place.video.at}
                label={
                  place.video.at != null ? t.evidence.at(clock(place.video.at)) : t.place.fromVideo
                }
              />
            )}
          </section>
        )
      )}

      <div className="mt-3 space-y-2.5">
        <p role="status" className="sr-only">
          {loading ? t.place.loading : ""}
        </p>
        {hours ? <Hours hours={hours} /> : loading && <Row widths="w-52" />}
        {address && (
          <p className="flex gap-3">
            <MapPin className="mt-0.5 size-4 shrink-0 text-tertiary" aria-hidden />
            <span>
              <bdi>{address}</bdi>
            </span>
          </p>
        )}
        {phone && (
          <a href={`tel:${phone.replace(/\s/g, "")}`} className="flex gap-3 hover:text-accent">
            <Phone className="mt-0.5 size-4 shrink-0 text-tertiary" aria-hidden />
            <span dir="ltr">{phoneShown}</span>
          </a>
        )}
        {website && (
          <a
            href={website}
            target="_blank"
            rel="noreferrer"
            className="flex gap-3 hover:text-accent"
          >
            <Globe className="mt-0.5 size-4 shrink-0 text-tertiary" aria-hidden />
            <span className="truncate" dir="ltr">
              {hostOf(website)}
            </span>
          </a>
        )}
        {loading && <Row widths="w-36" />}
        {d && <Mentions mentions={d.mentions} shown={place.video?.url} />}
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        {action}
        <a href={place.directions} target="_blank" rel="noreferrer" className={link}>
          <Navigation className="size-4" aria-hidden />
          {t.map.navigate}
        </a>
        <a href={place.mapsUrl} target="_blank" rel="noreferrer" className={link}>
          <MapPin className="size-4" aria-hidden />
          {t.map.open}
        </a>
        {reservable && (
          <a href={website ?? place.mapsUrl} target="_blank" rel="noreferrer" className={link}>
            <CalendarCheck className="size-4" aria-hidden />
            {t.place.reserve}
          </a>
        )}
        {phone && (
          <a href={`tel:${phone.replace(/\s/g, "")}`} className={clsx(link, "sm:hidden")}>
            <Phone className="size-4" aria-hidden />
            {t.place.call}
          </a>
        )}
        {tools && <span className="ms-auto flex items-center gap-2">{tools}</span>}
      </div>

      {(pager || source) && (
        <footer className="mt-3 flex items-center justify-between gap-3 text-[12px] text-tertiary">
          {pager ? (
            <span className="flex items-center gap-1">
              <button
                type="button"
                disabled={pager.index === 0}
                onClick={() => pager.onMove(pager.index - 1)}
                aria-label={t.place.previous}
                className="grid size-8 place-items-center rounded-full hover:bg-soft disabled:opacity-30"
              >
                <Back className="size-4" aria-hidden />
              </button>
              <span className="text-[13px] font-semibold text-secondary">
                {t.place.position(pager.index + 1, pager.count)}
              </span>
              <button
                type="button"
                disabled={pager.index >= pager.count - 1}
                onClick={() => pager.onMove(pager.index + 1)}
                aria-label={t.place.next}
                className="grid size-8 place-items-center rounded-full hover:bg-soft disabled:opacity-30"
              >
                <Forward className="size-4" aria-hidden />
              </button>
            </span>
          ) : (
            <span />
          )}
          {source && (
            <span className="text-end">
              {source === "google" ? t.place.sourceGoogle : t.place.sourceOsm}
              {d?.photo?.credit && (
                <>
                  {" · "}
                  {d.photo.credit_url ? (
                    <a href={d.photo.credit_url} target="_blank" rel="noreferrer">
                      {t.place.photoBy(d.photo.credit)}
                    </a>
                  ) : (
                    t.place.photoBy(d.photo.credit)
                  )}
                </>
              )}
            </span>
          )}
        </footer>
      )}
    </article>
  );
}

/** A website as people say it: its host, without "www.". */
function hostOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

/** A row of the card still on its way: its icon's place and a line of its length. */
function Row({ widths }: { widths: string }) {
  return (
    <span className="flex items-center gap-3 py-0.5">
      <Skeleton className="size-4 shrink-0" />
      <Skeleton className={clsx("h-3.5", widths)} />
    </span>
  );
}

/** The place's photo, fading in over its kind's emoji once it has loaded: never an empty
 * frame, never a photo drawn line by line. */
function Thumb({ photo, emoji }: { photo: string | undefined; emoji: string }) {
  const [shown, setShown] = useState<string | null>(null);
  return (
    <span className="relative grid size-20 shrink-0 place-items-center overflow-hidden rounded-2xl bg-soft text-[34px]">
      <span aria-hidden>{emoji}</span>
      {photo && (
        <img
          src={photo}
          alt=""
          decoding="async"
          onLoad={() => setShown(photo)}
          className={clsx(
            "absolute inset-0 size-full object-cover transition-opacity duration-300",
            shown === photo ? "opacity-100" : "opacity-0",
          )}
        />
      )}
    </span>
  );
}
