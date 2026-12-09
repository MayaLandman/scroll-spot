import { clsx } from "clsx";
import { CalendarDays } from "lucide-react";
import { useNavigate } from "react-router";

import { useId, useMemo, useState, type FormEvent } from "react";

import { usePlaces } from "../../api/hooks";
import { useCreateTrip } from "../../api/trips";
import { Button } from "../../components/Button";
import { useI18n } from "../../i18n/context";
import { flag } from "../../lib/places";
import { destinationsOf, type DestinationOption } from "../../lib/trips";

const norm = (s: string) => s.normalize("NFKC").toLocaleLowerCase().trim();

/** "Where to?" and, optionally, when. The destinations offered are where the user has
 * saved places, so the new trip opens with them already on its shortlist. */
export function NewTripPage() {
  const { t, lang } = useI18n();
  const navigate = useNavigate();
  const places = usePlaces().data;
  const create = useCreateTrip();
  const list = useId();
  const [where, setWhere] = useState("");
  const [picked, setPicked] = useState<DestinationOption | null>(null);
  const [open, setOpen] = useState(false);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");

  const options = useMemo(
    () =>
      destinationsOf(places ?? [], lang)
        .filter((o) => norm(o.label).includes(norm(where)))
        .slice(0, 6),
    [places, lang, where],
  );

  const choose = (option: DestinationOption) => {
    setPicked(option);
    setWhere(option.label);
    setOpen(false);
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const label = where.trim();
    if (!label) return;
    // One date given means a one-day trip; the server needs both or neither.
    const [from, to] = [start || end, end || start].sort();
    create.mutate(
      {
        title: t.trips.titleFor(label),
        destination: {
          label,
          city: picked?.label === label ? picked.city : null,
          country_code: picked?.label === label ? picked.country_code : null,
        },
        start_date: from || null,
        end_date: to || null,
      },
      { onSuccess: (trip) => navigate(`/trips/${trip.id}`, { replace: true }) },
    );
  };

  const field =
    "rounded-2xl bg-surface ring-1 ring-hairline focus-within:ring-2 focus-within:ring-accent/40";
  return (
    <form onSubmit={submit} className="mx-auto max-w-xl space-y-4 pt-14 pb-10">
      <h1 className="pb-4 text-center text-[40px] font-semibold">{t.trips.createTitle}</h1>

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
            required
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
                key={`${option.label}|${option.city ?? ""}`}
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
                <span className="text-[14px] text-secondary">{t.trips.saved(option.count)}</span>
              </li>
            ))}
          </ul>
        )}
      </div>

      <fieldset className={clsx(field, "px-5 pt-2.5 pb-3")}>
        <legend className="sr-only">{t.trips.dates}</legend>
        <p aria-hidden className="text-[13px] font-semibold text-secondary">
          {t.trips.dates}
        </p>
        <div className="mt-1 grid grid-cols-2 divide-x divide-hairline rtl:divide-x-reverse">
          <DateField label={t.trips.start} value={start} onChange={setStart} />
          <DateField label={t.trips.end} value={end} onChange={setEnd} min={start} />
        </div>
      </fieldset>

      {create.isError && <p className="text-center text-[15px] text-pin">{t.errors.generic}</p>}
      <div className="flex justify-center pt-4">
        <Button
          type="submit"
          size="lg"
          disabled={create.isPending || !where.trim()}
          className="min-w-56"
        >
          {t.trips.create}
        </Button>
      </div>
    </form>
  );
}

function DateField({
  label,
  value,
  onChange,
  min,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  min?: string;
}) {
  return (
    <label className="flex items-center gap-2 px-3 first:ps-0 last:pe-0">
      <CalendarDays className="size-4 shrink-0 text-tertiary" aria-hidden />
      <span className="sr-only">{label}</span>
      <input
        type="date"
        value={value}
        min={min || undefined}
        onChange={(e) => onChange(e.target.value)}
        className="min-w-0 flex-1 bg-transparent text-[16px] outline-none"
      />
    </label>
  );
}
