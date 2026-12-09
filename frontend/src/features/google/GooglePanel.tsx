import { clsx } from "clsx";
import { RefreshCw, X } from "lucide-react";

import { useEffect, useRef } from "react";

import {
  useGoogle,
  useImportGoogleList,
  useSyncGoogle,
  useUnlinkGoogleList,
  type LinkedList,
} from "../../api/google";
import { Fold } from "../../components/Fold";
import { useI18n } from "../../i18n/context";
import { timeAgo } from "../../lib/time";
import { LinkListForm } from "./LinkListForm";

/** The user's Google Maps lists, linked: what is in them is marked here by itself. Opening
 * the page reads them again when the last read is a few minutes old. */
export function GooglePanel() {
  const { t } = useI18n();
  const google = useGoogle();
  const sync = useSyncGoogle();
  const synced = useRef(false);
  const lists = google.data?.lists ?? [];
  const linked = lists.length > 0;

  useEffect(() => {
    if (synced.current || !linked) return;
    synced.current = true;
    sync.mutate(false);
  }, [linked, sync]);

  const state = sync.data;
  return (
    <section className="rounded-3xl bg-surface px-5 py-2 ring-1 ring-hairline">
      <Fold
        defaultOpen={lists.length === 0}
        summary={
          <div className="flex flex-wrap items-baseline justify-between gap-x-3">
            <h2 className="text-[21px] font-semibold">{t.google.panelTitle}</h2>
            <span className="text-[14px] text-secondary">
              {lists.length ? t.google.linkedCount(lists.length) : t.google.notLinked}
            </span>
          </div>
        }
      >
        <p className="text-[15px] text-secondary">{t.google.panelBody}</p>
        {lists.length > 0 && (
          <ul className="space-y-2">
            {lists.map((item) => (
              <ListRow key={item.list.id} item={item} />
            ))}
          </ul>
        )}
        {state && state.marked > 0 && (
          <p className="text-[14px] text-success">{t.google.marked(state.marked)}</p>
        )}
        {state && state.errors.length > 0 && (
          <p className="text-[14px] text-pin">{t.google.errors(state.errors.join(", "))}</p>
        )}
        <LinkListForm />
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 pb-3">
          {linked && (
            <button
              type="button"
              onClick={() => sync.mutate(true)}
              disabled={sync.isPending}
              className="inline-flex items-center gap-1.5 text-[14px] font-semibold text-secondary hover:text-ink"
            >
              <RefreshCw
                className={clsx("size-3.5", sync.isPending && "animate-spin")}
                aria-hidden
              />
              {t.google.sync}
            </button>
          )}
        </div>
      </Fold>
    </section>
  );
}

function ListRow({ item }: { item: LinkedList }) {
  const { t, lang } = useI18n();
  const unlink = useUnlinkGoogleList();
  const importList = useImportGoogleList();
  const { list, matched, missing } = item;
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-2xl bg-soft px-4 py-3">
      <div className="min-w-0 flex-1">
        {list.url ? (
          <a
            href={list.url}
            target="_blank"
            rel="noreferrer"
            className="font-semibold hover:underline"
          >
            {list.title}
          </a>
        ) : (
          <span className="font-semibold">{list.title}</span>
        )}
        <p className="text-[13px] text-secondary">
          {t.google.listMeta(list.count, matched)} ·{" "}
          {t.google.synced(timeAgo(new Date(list.synced_at * 1000).toISOString(), lang))}
        </p>
      </div>
      {missing > 0 && (
        <button
          type="button"
          onClick={() => importList.mutate(list.id)}
          disabled={importList.isPending}
          className="h-8 rounded-full bg-accent-soft px-3 text-[13px] font-semibold text-accent"
        >
          {t.google.importMissing(missing)}
        </button>
      )}
      <button
        type="button"
        onClick={() => unlink.mutate(list.id)}
        aria-label={`${t.google.unlink}: ${list.title}`}
        title={t.google.unlink}
        className="grid size-8 place-items-center rounded-full text-tertiary hover:bg-fill hover:text-ink"
      >
        <X className="size-4" aria-hidden />
      </button>
    </li>
  );
}
