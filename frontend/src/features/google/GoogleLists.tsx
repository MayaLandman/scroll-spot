import { clsx } from "clsx";
import { ChevronDown, ChevronUp, Plus, RefreshCw, Search, SlidersHorizontal } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { useGoogle, useLiveGoogleSync, type LinkedList } from "../../api/google";
import { usePlaces } from "../../api/hooks";
import {
  DEFAULT_PREFERENCES,
  usePreferences,
  useSetPreferences,
  type KindsDetail,
  type ListsBy,
  type Preferences,
} from "../../api/preferences";
import { Button } from "../../components/Button";
import { Choice } from "../../components/Choice";
import { InfoTip } from "../../components/InfoTip";
import { Sheet } from "../../components/Sheet";
import { listNamed } from "../../lib/listTitle";
import { useI18n } from "../../i18n/context";
import { categoryEmoji, categoryLabel } from "../../lib/categories";
import { linkedInOrder, listsToCreate, type ListToCreate } from "../../lib/googleLists";
import { useKindOf } from "../lists/useKindOf";
import { flag } from "../../lib/places";
import { timeAgo } from "../../lib/time";
import { LinkListForm } from "./LinkListForm";
import { ListSheet } from "./ListSheet";
import { SaveToGoogleButton } from "./SaveToGoogle";

/** Lists worth starting shown at first; the rest wait behind "more suggestions". */
const SUGGESTIONS_SHOWN = 3;
/** Linked lists shown before "Show all": full rows in two columns and in three. More than
 * these, and they can be found by name. */
const LISTS_SHOWN = 6;

const ago = (seconds: number, lang: string) =>
  timeAgo(new Date(seconds * 1000).toISOString(), lang);

/** The user's Google Maps lists, linked and kept in step: each a card with its icon and
 * how it lines up with My lists, opening to manage it. New places in them come into My
 * lists by themselves, and saved places in them are marked. */
export function GoogleLists() {
  const { t, lang } = useI18n();
  const lists = useGoogle().data?.lists ?? [];
  // Kept running without linked lists too: the same pass tidies saved places (their
  // town, country and category).
  const { last, syncing, refresh } = useLiveGoogleSync(true);
  const [open, setOpen] = useState<string | null>(null);
  const [linking, setLinking] = useState(false);
  const [dividing, setDividing] = useState(false);
  // How the lists are divided is asked once by itself, when the first list is linked:
  // the moment the answer starts to matter. After that it waits behind its chip.
  const loaded = useGoogle().data !== undefined;
  const linkedBefore = useRef<number | null>(null);
  useEffect(() => {
    if (!loaded) return;
    if (linkedBefore.current === 0 && lists.length > 0) setDividing(true);
    linkedBefore.current = lists.length;
  }, [loaded, lists.length]);
  // Many lists don't all show: the first few, the rest on asking (progressive
  // disclosure, as "More suggestions" below does). Lists with places that fit them come
  // first, so what there is to do is in view.
  const [all, setAll] = useState(false);
  // Found by name, every list that goes by it shows, folded or not.
  const [name, setName] = useState("");
  const ordered = linkedInOrder(lists, lang);
  const found = name.trim() ? ordered.filter((l) => listNamed(l.list, name)) : null;
  const shown = found ?? (all ? ordered : ordered.slice(0, LISTS_SHOWN));
  const hidden = found ? 0 : lists.length - LISTS_SHOWN;
  const current = lists.find((l) => l.list.id === open) ?? null;
  const newest = Math.max(0, ...lists.map((l) => l.list.synced_at));

  return (
    <section className="space-y-3">
      <div className="flex items-center gap-1 px-1">
        <h2 className="text-[24px] font-semibold">{t.google.panelTitle}</h2>
        <InfoTip about={t.google.panelTitle}>
          <span className="block">{t.google.panelBody}</span>
          <span className="mt-2 block">{t.google.panelRich}</span>
        </InfoTip>
      </div>
      {last && last.added > 0 && (
        <p className="px-1 text-[14px] font-semibold text-success">{t.google.added(last.added)}</p>
      )}
      {last && last.errors.length > 0 && (
        <p className="px-1 text-[14px] text-pin">{t.google.errors(last.errors.join(", "))}</p>
      )}
      {lists.length > 0 ? (
        // The linked lists' own row, above them where it always is: how many, their sync
        // (how fresh, and asking again), and linking one more (not a tile after the few
        // shown, with the rest folded below it).
        <div className="flex flex-wrap items-center justify-between gap-2 px-1 pt-1">
          <span className="flex flex-wrap items-center gap-x-3 gap-y-2">
            <span className="text-[14px] text-secondary">{t.google.linkedCount(lists.length)}</span>
            <button
              type="button"
              onClick={refresh}
              disabled={syncing}
              className="inline-flex items-center gap-2 rounded-full bg-surface px-3 py-1.5 text-[13px] font-semibold text-secondary ring-1 ring-hairline hover:text-ink"
            >
              <span className="relative flex size-2">
                <span className="absolute inline-flex size-full animate-ping rounded-full bg-success opacity-50 motion-reduce:hidden" />
                <span className="relative inline-flex size-2 rounded-full bg-success" />
              </span>
              {t.google.live} · {t.google.synced(ago(newest, lang))}
              <RefreshCw className={clsx("size-3.5", syncing && "animate-spin")} aria-hidden />
            </button>
            <DivisionChip onOpen={() => setDividing(true)} />
          </span>
          <Button
            variant="secondary"
            icon={<Plus className="size-4" aria-hidden />}
            onClick={() => setLinking((v) => !v)}
            aria-expanded={linking}
          >
            {t.google.addList}
          </Button>
        </div>
      ) : (
        <>
          <div className="px-1">
            <DivisionChip onOpen={() => setDividing(true)} />
          </div>
          <button
            type="button"
            onClick={() => setLinking((v) => !v)}
            aria-expanded={linking}
            className="flex min-h-32 w-full flex-col items-center justify-center gap-2 rounded-3xl border-2 border-dashed border-hairline p-4 text-[15px] font-semibold text-secondary hover:border-accent hover:text-accent"
          >
            <Plus className="size-5" aria-hidden />
            {t.google.addList}
          </button>
        </>
      )}
      {linking && <LinkListForm howOpen />}
      {lists.length > LISTS_SHOWN && (
        <label className="flex h-11 items-center gap-2 rounded-full bg-soft px-4 focus-within:ring-2 focus-within:ring-accent/40">
          <Search className="size-4 shrink-0 text-tertiary" aria-hidden />
          <input
            type="search"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={t.google.findList}
            aria-label={t.google.findList}
            className="min-w-0 flex-1 bg-transparent text-[15px] outline-none placeholder:text-tertiary"
          />
        </label>
      )}
      {found?.length === 0 && (
        <p role="status" className="px-1 text-[14px] text-secondary">
          {t.google.noListNamed(name.trim())}
        </p>
      )}
      {lists.length > 0 && (
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-2">
          {shown.map((item) => (
            <li key={item.list.id}>
              <ListCard item={item} onOpen={() => setOpen(item.list.id)} />
            </li>
          ))}
        </ul>
      )}
      {hidden > 0 && (
        <Button
          variant="secondary"
          className="w-full"
          aria-expanded={all}
          icon={
            all ? (
              <ChevronUp className="size-4" aria-hidden />
            ) : (
              <ChevronDown className="size-4" aria-hidden />
            )
          }
          onClick={() => setAll((v) => !v)}
        >
          {all ? t.google.fewerLists : t.google.allLists(lists.length)}
        </Button>
      )}
      <ListsToCreate lists={lists} />
      <ListSheet item={current} onClose={() => setOpen(null)} />
      <Sheet
        open={dividing}
        onClose={() => setDividing(false)}
        title={t.google.division.title}
        closeLabel={t.guided.close}
      >
        <p className="mb-4 text-[15px] text-secondary">{t.google.division.intro}</p>
        <Division onChange={refresh} />
      </Sheet>
    </section>
  );
}

/** How the lists are divided now, as a quiet chip beside the lists' own controls: a choice
 * made once and rarely changed stays near what it shapes without standing above it
 * (Apple's and Android's guidelines on settings). It opens the two questions. */
function DivisionChip({ onOpen }: { onOpen: () => void }) {
  const { t } = useI18n();
  const prefs = usePreferences().data ?? DEFAULT_PREFERENCES;
  const now = t.google.division.now(prefs.lists_by, prefs.kinds);
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-label={`${t.google.division.title}: ${now}`}
      className="inline-flex items-center gap-2 rounded-full bg-surface px-3 py-1.5 text-[13px] font-semibold text-secondary ring-1 ring-hairline hover:text-ink"
    >
      <SlidersHorizontal className="size-3.5" aria-hidden />
      {now}
    </button>
  );
}

const LISTS_BY: ListsBy[] = ["kind", "place", "both"];
const KINDS: KindsDetail[] = ["general", "specific"];

/** How the user divides their places, two questions over their lists: how their Google
 * Maps lists are organised (by kind of place, by city, or both), and how finely kinds
 * are divided (generally, "Restaurants"; or specifically, "Sushi" and "Pizzerias"
 * apart). My lists, the lists suggested to start and the places suggested for each list
 * follow them; nothing in Google Maps changes. Each a statement in the user's words with
 * an example under each choice, applied at once and changeable any time. */
function Division({ onChange }: { onChange: () => void }) {
  const { t } = useI18n();
  const prefs = usePreferences().data ?? DEFAULT_PREFERENCES;
  const set = useSetPreferences();
  // The places offered each list now are judged in the sync that follows.
  const pick = (change: Partial<Preferences>) => set.mutate(change, { onSuccess: onChange });
  return (
    <div className="space-y-4">
      <Choice
        title={t.google.listsBy.title}
        aside={
          <InfoTip about={t.google.listsBy.title}>{t.google.listsBy.hint[prefs.lists_by]}</InfoTip>
        }
        options={LISTS_BY.map((by) => ({
          value: by,
          label: t.google.listsBy[by],
          example: t.google.listsBy.example[by],
        }))}
        current={prefs.lists_by}
        onPick={(by) => pick({ lists_by: by })}
      />
      {prefs.lists_by === "place" ? (
        <p className="px-1 text-[15px] leading-relaxed text-secondary">
          {t.google.division.cityNote}
        </p>
      ) : (
        <Choice
          title={t.google.kinds.title}
          aside={<InfoTip about={t.google.kinds.title}>{t.google.kinds.hint}</InfoTip>}
          options={KINDS.map((detail) => ({
            value: detail,
            label: t.google.kinds[detail],
            example: t.google.kinds.example[detail],
          }))}
          current={prefs.kinds}
          onPick={(detail) => pick({ kinds: detail })}
        />
      )}
    </div>
  );
}

/** Lists worth starting in Google Maps, as the user organises lists ("8 bakeries",
 * "Rome", "Restaurants in Rome"), each a tap from becoming one: Google Maps opens them as
 * a list to save, and its link comes back here. The biggest few first; the rest on asking. */
function ListsToCreate({ lists }: { lists: LinkedList[] }) {
  const { t, lang } = useI18n();
  const places = usePlaces().data ?? [];
  const by = usePreferences().data?.lists_by ?? "kind";
  const [all, setAll] = useState(false);
  const kindOf = useKindOf();
  const groups = listsToCreate(places, lists, by, lang, kindOf);
  // Named as it would be in Google Maps: its kind, its city, or its kind in its city.
  const listName = ({ kind, city }: ListToCreate) => {
    const kindName = kind ? categoryLabel(t.categoriesPlural, kind) : null;
    if (kindName && city) return t.google.kindIn(kindName, city.city);
    return kindName ?? city?.city ?? "";
  };
  if (groups.length === 0) return null;
  const shown = all ? groups : groups.slice(0, SUGGESTIONS_SHOWN);
  const hidden = groups.length - SUGGESTIONS_SHOWN;
  return (
    <div className="space-y-2 pt-2">
      <h3 className="flex items-center gap-1 px-1 text-[17px] font-semibold">
        {t.google.toCreateTitle}
        <InfoTip about={t.google.toCreateTitle}>{t.google.createHint}</InfoTip>
      </h3>
      <ul className="space-y-2">
        {shown.map((group) => (
          <li key={group.key} className="space-y-2 rounded-3xl bg-soft p-4">
            <p className="flex items-center gap-2 text-[15px] font-semibold">
              <span aria-hidden className="text-[20px]">
                {group.kind ? categoryEmoji(group.kind) : flag(group.city?.countryCode)}
              </span>
              {t.google.toCreate(listName(group), group.places.length)}
            </p>
            <SaveToGoogleButton
              variant="secondary"
              label={t.google.createList}
              ids={group.places.map((p) => p.id)}
            />
          </li>
        ))}
      </ul>
      {hidden > 0 && (
        <div className="flex justify-center">
          <Button
            variant="plain"
            aria-expanded={all}
            icon={
              all ? (
                <ChevronUp className="size-4" aria-hidden />
              ) : (
                <ChevronDown className="size-4" aria-hidden />
              )
            }
            onClick={() => setAll((v) => !v)}
          >
            {all ? t.google.fewerSuggestions : t.google.moreSuggestions(hidden)}
          </Button>
        </div>
      )}
    </div>
  );
}

function ListCard({ item, onOpen }: { item: LinkedList; onOpen: () => void }) {
  const { t } = useI18n();
  const { list, matched, missing, suggested } = item;
  return (
    <button
      type="button"
      onClick={onOpen}
      className="flex h-full w-full flex-col items-start gap-2 rounded-3xl bg-surface p-4 text-start ring-1 ring-hairline transition-shadow hover:shadow-[var(--shadow-card)]"
    >
      <span className="grid size-11 place-items-center rounded-2xl bg-soft text-[24px]" aria-hidden>
        {list.icon ?? "📍"}
      </span>
      <span className="line-clamp-2 text-[16px] font-semibold leading-snug">
        <bdi>{list.title}</bdi>
      </span>
      <span className="text-[13px] text-secondary">
        {t.google.places(list.count)} · {t.google.inLists(matched)}
      </span>
      {(missing > 0 || suggested.length > 0 || list.count === 0) && (
        <span className="flex flex-wrap gap-1.5">
          {list.count === 0 && (
            <span className="rounded-full bg-warning-soft px-2 py-0.5 text-[12px] font-semibold">
              {t.google.places(0)}
            </span>
          )}
          {missing > 0 && (
            <span className="rounded-full bg-accent-soft px-2 py-0.5 text-[12px] font-semibold text-accent">
              {t.google.notSavedYet}
            </span>
          )}
          {suggested.length > 0 && (
            <span className="rounded-full bg-soft px-2 py-0.5 text-[12px] font-semibold text-secondary">
              {t.google.toAdd(suggested.length)}
            </span>
          )}
        </span>
      )}
    </button>
  );
}
