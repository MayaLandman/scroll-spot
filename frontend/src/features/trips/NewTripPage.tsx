import { Plus, X } from "lucide-react";
import { clsx } from "clsx";
import { useNavigate } from "react-router";

import { useEffect, useId, useMemo, useRef, useState, type FormEvent } from "react";

import { usePlaces } from "../../api/hooks";
import { useDestinations } from "../../api/places";
import { useCreateTrip } from "../../api/trips";
import { Button } from "../../components/Button";
import { DateRangeField } from "../../components/DateRangeField";
import { useI18n } from "../../i18n/context";
import { usePageTitle } from "../../lib/pageTitle";
import { allCountries } from "../../lib/countries";
import { countryName } from "../../lib/localize";
import { flag } from "../../lib/places";
import { destinationsOf, type DestinationOption } from "../../lib/trips";

const norm = (s: string) => s.normalize("NFKC").toLocaleLowerCase().trim();

function sameDestination(a: DestinationOption, b: DestinationOption) {
  return (
    norm(a.city || a.label) === norm(b.city || b.label) &&
    (!a.country_code || !b.country_code || a.country_code === b.country_code) &&
    (!a.region || !b.region || a.region === b.region)
  );
}

/** "Where to?" and, optionally, when. Offered first are the places the user has saved
 * places in (the new trip opens with them on its shortlist), then any country, then any
 * city or town in the world, all named in the app's language. */
export function NewTripPage() {
  const { t, lang } = useI18n();
  usePageTitle(t.trips.new);
  const navigate = useNavigate();
  const places = usePlaces().data;
  const create = useCreateTrip();
  const list = useId();
  const [where, setWhere] = useState("");
  const [picked, setPicked] = useState<DestinationOption | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const [route, setRoute] = useState<DestinationOption[]>([]);
  const [open, setOpen] = useState(false);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");

  // The world's cities are asked for once typing pauses.
  const [asked, setAsked] = useState("");
  useEffect(() => {
    const wait = setTimeout(() => setAsked(where), 300);
    return () => clearTimeout(wait);
  }, [where]);
  const world = useDestinations(asked, lang).data;

  const options = useMemo(() => {
    const q = norm(where);
    const saved = destinationsOf(places ?? [], lang).filter((o) => norm(o.label).includes(q));
    const taken = new Set(saved.map((o) => `${o.country_code}|${norm(o.city ?? "")}`));
    const countries: DestinationOption[] = q
      ? allCountries(lang)
          .filter((c) => norm(c.name).startsWith(q) && !taken.has(`${c.code}|`))
          .map((c) => ({ label: c.name, city: null, country_code: c.code, count: 0 }))
      : [];
    const cities: DestinationOption[] = (world ?? [])
      .filter((d) => !taken.has(`${d.country_code}|${norm(d.city ?? "")}`))
      .map((d) => ({ ...d, count: 0 }));
    return [...saved, ...countries, ...cities]
      .filter((o) => !route.some((d) => sameDestination(o, d)))
      .slice(0, 8);
  }, [places, lang, where, world, route]);

  const choose = (option: DestinationOption) => {
    setPicked(option);
    setWhere(option.label);
    setOpen(false);
  };

  const current = picked ?? { label: where.trim(), city: null, country_code: null, count: 0 };
  const canAppend = !!current.label && !route.some((d) => sameDestination(d, current));
  const destinations = canAppend ? [...route, current] : route;
  const invalid = !destinations.length || (!!where.trim() && !canAppend);
  const canPlan = !!(start || end) && destinations.some((d) => d.count > 0);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (invalid) return;
    const [destination, ...additional_destinations] = destinations.map(
      ({ label, city, country_code, region, lat, lon, names }) => ({
        label,
        city,
        country_code,
        region: region ?? null,
        lat: lat ?? null,
        lon: lon ?? null,
        names: names ?? {},
      }),
    );
    const preview = (e.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "auto";
    // One date given means a one-day trip; the server needs both or neither.
    const [from, to] = [start || end, end || start].sort();
    create.mutate(
      {
        destination,
        additional_destinations,
        start_date: from || null,
        end_date: to || null,
      },
      {
        onSuccess: (trip) =>
          navigate(`/trips/${trip.id}${preview ? "?plan=auto" : ""}`, { replace: true }),
      },
    );
  };

  const field =
    "rounded-2xl bg-surface ring-1 ring-hairline focus-within:ring-2 focus-within:ring-accent/40";
  return (
    <form onSubmit={submit} className="mx-auto max-w-xl space-y-4 pt-14 pb-10">
      <header className="pb-3 text-center">
        <h1 className="font-sans text-[38px] font-bold">{t.trips.createTitle}</h1>
        <p className="mx-auto mt-2 max-w-sm text-secondary">{t.planner.datesHelp}</p>
      </header>

      {route.length > 0 && (
        <ol className="flex flex-wrap gap-2">
          {route.map((d, i) => (
            <li
              key={i}
              className="flex items-center gap-2 rounded-2xl border border-hairline bg-surface ps-3 font-semibold"
            >
              <span className="text-accent">{i + 1}</span>
              <bdi className="break-all">{d.label}</bdi>
              <button
                type="button"
                aria-label={t.trips.removeDestination + " " + d.label}
                className="grid size-10 shrink-0 place-items-center rounded-full hover:bg-soft"
                onClick={() => setRoute(route.filter((_, j) => i !== j))}
              >
                <X className="size-4" />
              </button>
            </li>
          ))}
        </ol>
      )}
      <div className="relative">
        <label className={clsx(field, "flex h-14 items-center gap-3 px-5")}>
          <span className="shrink-0 text-[17px] font-semibold">{t.trips.where}</span>
          <input
            role="combobox"
            aria-expanded={open && options.length > 0}
            aria-controls={list}
            value={where}
            onChange={(e) => {
              setWhere(e.target.value);
              setPicked(null);
              setOpen(true);
            }}
            onFocus={() => setOpen(true)}
            onBlur={() => setOpen(false)}
            placeholder={t.trips.wherePlaceholder}
            autoComplete="off"
            ref={input}
            required={!route.length}
            className="min-w-0 flex-1 bg-transparent text-[17px] outline-none placeholder:text-tertiary"
          />
        </label>
        {open && options.length > 0 && (
          <ul
            id={list}
            role="listbox"
            className="absolute inset-x-0 top-full z-20 mt-2 overflow-hidden rounded-2xl bg-surface py-1.5 shadow-[var(--shadow-card)] ring-1 ring-hairline"
          >
            {options.map((option) => (
              <li
                key={`${option.label}|${option.city ?? ""}|${option.country_code ?? ""}|${option.region ?? ""}`}
                role="option"
                aria-selected={picked === option}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => choose(option)}
                className="flex cursor-pointer items-center gap-3 px-5 py-3 hover:bg-soft"
              >
                <span aria-hidden className="text-[20px]">
                  {flag(option.country_code) || "📍"}
                </span>
                <span className="flex-1 font-semibold">{option.label}</span>
                <span className="text-[14px] text-secondary">
                  {option.count > 0
                    ? [t.trips.saved(option.count), countryName(option.country_code, lang)]
                        .filter(Boolean)
                        .join(" · ")
                    : option.city
                      ? // The region tells two towns of one name apart (Cervino, Campania).
                        [option.region, countryName(option.country_code, lang)]
                          .filter(Boolean)
                          .join(", ")
                      : null}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>

      {route.length < 19 && (
        <button
          type="button"
          disabled={!canAppend || create.isPending}
          className="flex min-h-10 items-center gap-1.5 rounded-full px-3 text-[15px] font-semibold text-accent hover:bg-soft disabled:text-secondary disabled:opacity-60"
          onClick={() => {
            setRoute(destinations);
            setWhere("");
            setAsked("");
            setPicked(null);
            input.current?.focus();
          }}
        >
          <Plus className="size-4" />
          {t.trips.addDestination}
        </button>
      )}
      <div className="space-y-1.5">
        <p className="px-1 text-[13px] font-semibold text-secondary">{t.trips.dates}</p>
        <DateRangeField
          start={start}
          end={end}
          onChange={(from, to) => {
            setStart(from);
            setEnd(to);
          }}
        />
      </div>

      {create.isError && <p className="text-center text-[15px] text-pin">{t.errors.generic}</p>}
      <div className="flex flex-wrap justify-center gap-3 pt-4">
        {canPlan && (
          <Button type="submit" value="auto" size="lg" disabled={create.isPending || invalid}>
            {t.planner.build}
          </Button>
        )}
        <Button
          type="submit"
          variant={canPlan ? "secondary" : "primary"}
          size="lg"
          disabled={create.isPending || invalid}
          className="min-w-56"
        >
          {t.trips.create}
        </Button>
      </div>
    </form>
  );
}
