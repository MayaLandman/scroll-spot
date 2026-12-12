import { clsx } from "clsx";
import { Link2, LoaderCircle, Plus, Search } from "lucide-react";
import { useNavigate } from "react-router";

import { useId, useMemo, useState, type KeyboardEvent } from "react";

import { useAnalyze, usePlaces } from "../../api/hooks";
import { CategoryIcon } from "../../components/CategoryIcon";
import { useI18n } from "../../i18n/context";
import { nameOf } from "../../lib/localize";
import { flag } from "../../lib/places";
import { suggest, type Suggestion } from "../../lib/search";

type Option = Suggestion | { kind: "all"; q: string } | { kind: "add"; q: string };

/** The top bar's field, from any screen: paste a video link to find its places, or type a
 * place, city or country to find it in the saved lists. */
export function SearchBar({ className }: { className?: string }) {
  const { t, lang } = useI18n();
  const navigate = useNavigate();
  const places = usePlaces().data;
  const analyze = useAnalyze();
  const list = useId();
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);

  const options = useMemo<Option[]>(() => {
    const found = suggest(places ?? [], text, lang);
    if (found[0]?.kind === "link" || !text.trim()) return found;
    const q = text.trim();
    // Not in the lists yet? Add it by hand, looked for on the map.
    return [...found, { kind: "all", q }, ...(q.length >= 2 ? [{ kind: "add", q } as const] : [])];
  }, [places, text, lang]);

  const reset = () => {
    setText("");
    setOpen(false);
    (document.activeElement as HTMLElement | null)?.blur();
  };
  const browse = (q: string) => {
    navigate(`/lists?${new URLSearchParams({ q })}`);
    reset();
  };
  const choose = (option: Option) => {
    switch (option.kind) {
      case "link":
        return analyze.mutate(
          { urls: option.urls, language: lang },
          {
            onSuccess: (jobs) => {
              if (jobs[0]) navigate(`/?job=${jobs[0].id}`);
              window.scrollTo({ top: 0 });
              reset();
            },
          },
        );
      case "place":
        return browse(option.place.name);
      case "all":
        return browse(option.q);
      case "add":
        navigate(`/lists?${new URLSearchParams({ add: option.q })}`);
        return reset();
      default:
        return browse(option.label);
    }
  };

  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      setOpen(true);
      const step = e.key === "ArrowDown" ? 1 : -1;
      setActive((i) => (i + step + options.length) % Math.max(options.length, 1));
    } else if (e.key === "Enter" && options[active]) {
      e.preventDefault();
      choose(options[active]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  const showing = open && options.length > 0;
  return (
    <div className={clsx("relative", className)}>
      <div className="flex h-10 items-center gap-2 rounded-full bg-soft px-3.5 ring-1 ring-transparent transition-shadow focus-within:bg-surface focus-within:ring-2 focus-within:ring-accent/40">
        {analyze.isPending ? (
          <LoaderCircle className="size-4 shrink-0 animate-spin text-secondary" aria-hidden />
        ) : (
          <Search className="size-4 shrink-0 text-tertiary" aria-hidden />
        )}
        <input
          role="combobox"
          aria-expanded={showing}
          aria-controls={list}
          aria-activedescendant={showing ? `${list}-${active}` : undefined}
          aria-label={t.search.placeholder}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setActive(0);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setOpen(false)}
          onKeyDown={onKeyDown}
          placeholder={t.search.placeholder}
          autoComplete="off"
          spellCheck={false}
          className="min-w-0 flex-1 bg-transparent text-[15px] outline-none placeholder:text-tertiary"
        />
      </div>
      {showing && (
        <ul
          id={list}
          role="listbox"
          className="absolute inset-x-0 top-full z-40 mt-2 overflow-hidden rounded-2xl bg-surface py-1.5 shadow-[var(--shadow-card)] ring-1 ring-hairline"
        >
          {options.map((option, i) => (
            <li
              key={i}
              id={`${list}-${i}`}
              role="option"
              aria-selected={i === active}
              // Keep the field focused, so the click lands before the list closes on blur.
              onMouseDown={(e) => e.preventDefault()}
              onMouseEnter={() => setActive(i)}
              onClick={() => choose(option)}
              className={clsx(
                "flex cursor-pointer items-center gap-3 px-4 py-2.5 text-[15px]",
                i === active && "bg-soft",
              )}
            >
              <OptionRow option={option} />
            </li>
          ))}
        </ul>
      )}
      {analyze.isError && (
        <p
          role="alert"
          className="absolute inset-x-0 top-full mt-2 rounded-2xl bg-surface px-4 py-2.5 text-[14px] shadow-[var(--shadow-card)] ring-1 ring-hairline"
        >
          {t.errors.generic}
        </p>
      )}
    </div>
  );
}

function OptionRow({ option }: { option: Option }) {
  const { t, lang } = useI18n();
  const lead = "grid size-7 shrink-0 place-items-center rounded-full bg-tile text-[15px]";
  switch (option.kind) {
    case "link":
      return (
        <>
          <span className={clsx(lead, "text-accent")}>
            <Link2 className="size-4" aria-hidden />
          </span>
          <span className="font-semibold">{t.search.analyze(option.urls.length)}</span>
        </>
      );
    case "all":
      return (
        <>
          <span className={clsx(lead, "text-secondary")}>
            <Search className="size-4" aria-hidden />
          </span>
          <span className="truncate text-secondary">{t.search.all(option.q)}</span>
        </>
      );
    case "add":
      return (
        <>
          <span className={clsx(lead, "text-accent")}>
            <Plus className="size-4" aria-hidden />
          </span>
          <span className="truncate text-secondary">{t.search.add(option.q)}</span>
        </>
      );
    case "place":
      return (
        <>
          <span className={lead}>
            <CategoryIcon category={option.place.category} />
          </span>
          <span className="min-w-0 flex-1 truncate font-semibold">
            {nameOf(option.place, lang)}
          </span>
          {option.city && (
            <span className="shrink-0 text-[13px] text-secondary">{option.city}</span>
          )}
        </>
      );
    default:
      return (
        <>
          <span className={lead} aria-hidden>
            {flag(option.code) || "📍"}
          </span>
          <span className="min-w-0 flex-1 truncate font-semibold">{option.label}</span>
          <span className="shrink-0 text-[13px] text-secondary">
            {t.search.count(option.count)}
          </span>
        </>
      );
  }
}
