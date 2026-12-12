import { CheckCircle2, ExternalLink } from "lucide-react";
import { useState } from "react";

import { Button } from "../../components/Button";
import { CopyNote } from "../../components/CopyNote";
import { Sheet } from "../../components/Sheet";
import { useI18n } from "../../i18n/context";

export interface GuidedItem {
  key: string;
  name: string;
  place?: string | null;
  why?: string | null;
  mapsUrl: string;
  note?: string;
}

/** Walks through places one at a time: open it in Google Maps, save it there, come back,
 * tap next. Google Maps has no API for saved lists, so this is the fastest honest path. */
export function GuidedAdd({
  items,
  open,
  onClose,
  onAdded,
  lead,
  how,
}: {
  items: GuidedItem[];
  open: boolean;
  onClose: () => void;
  onAdded: (item: GuidedItem) => Promise<unknown> | void;
  /** Why the places go one at a time, shown with the first. */
  lead?: string;
  /** What to do with each in Google Maps, when not the usual (a list to pick, say). */
  how?: string;
}) {
  const { t } = useI18n();
  return (
    <Sheet open={open} onClose={onClose} title={t.guided.title} closeLabel={t.guided.close}>
      <Steps items={items} onClose={onClose} onAdded={onAdded} lead={lead} how={how} />
    </Sheet>
  );
}

/** Mounted fresh each time the sheet opens, so it always starts at the first place. */
function Steps({
  items,
  onClose,
  onAdded,
  lead,
  how,
}: {
  items: GuidedItem[];
  onClose: () => void;
  onAdded: (item: GuidedItem) => Promise<unknown> | void;
  lead?: string;
  how?: string;
}) {
  const { t } = useI18n();
  const [index, setIndex] = useState(0);
  const [opened, setOpened] = useState(false);
  const [added, setAdded] = useState(0);

  const item = items[index];
  const finished = index >= items.length;
  const advance = () => {
    setIndex((i) => i + 1);
    setOpened(false);
  };

  return finished ? (
    <div className="py-6 text-center">
      <CheckCircle2 className="mx-auto size-14 text-success" strokeWidth={1.6} aria-hidden />
      <p className="mt-4 font-display text-[24px] font-semibold">{t.guided.doneTitle}</p>
      <p className="mt-1 text-secondary">{t.guided.doneBody(added)}</p>
      <Button className="mt-6 w-full" size="lg" onClick={onClose}>
        {t.guided.close}
      </Button>
    </div>
  ) : (
    item && (
      <div>
        {lead && index === 0 && <p className="mb-4 text-[15px] text-secondary">{lead}</p>}
        <div
          className="h-1 overflow-hidden rounded-full bg-fill"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={items.length}
          aria-valuenow={index}
        >
          <div
            className="h-full rounded-full bg-action transition-[width] duration-500"
            style={{ width: `${(index / items.length) * 100}%` }}
          />
        </div>
        <p className="mt-3 text-[13px] text-secondary">{t.guided.step(index + 1, items.length)}</p>
        <p className="mt-1 font-display text-[28px] font-semibold leading-tight">{item.name}</p>
        {item.place && <p className="text-secondary">{item.place}</p>}
        {item.why && <p className="mt-3 text-[15px] leading-relaxed">{item.why}</p>}
        <p className="mt-5 text-[15px] text-secondary">{how ?? t.guided.how}</p>
        {item.note && (
          <div className="mt-3 rounded-2xl bg-soft px-4 py-3 ring-1 ring-hairline">
            <p className="text-[13px] font-medium text-secondary">{t.guided.noteTitle}</p>
            <div className="mt-1 break-words text-[15px]">
              {item.note.split("\n").map((line) => (
                <p key={line} dir="auto">
                  {line}
                </p>
              ))}
            </div>
          </div>
        )}

        <div className="mt-5 grid gap-2">
          <a
            href={item.mapsUrl}
            target="_blank"
            rel="noreferrer"
            onClick={() => setOpened(true)}
            className={
              opened
                ? "inline-flex h-12 items-center justify-center gap-2 rounded-full bg-fill font-medium text-action"
                : "inline-flex h-12 items-center justify-center gap-2 rounded-full bg-action font-medium text-action-ink"
            }
          >
            <ExternalLink className="size-4.5" aria-hidden />
            {t.guided.open}
          </a>
          {item.note && <CopyNote note={item.note} prominent />}
          <Button
            size="lg"
            variant={opened ? "primary" : "secondary"}
            onClick={async () => {
              await onAdded(item);
              setAdded((n) => n + 1);
              advance();
            }}
          >
            {index === items.length - 1 ? t.guided.finish : t.guided.next}
          </Button>
          <Button variant="plain" onClick={advance} className="mx-auto">
            {t.guided.skip}
          </Button>
        </div>
      </div>
    )
  );
}
