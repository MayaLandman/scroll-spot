import { ExternalLink, MapPinned } from "lucide-react";

import { useState } from "react";

import { useSaveToMaps, useGoogleEnabled, type SaveToMaps } from "../../api/google";
import { usePlaces, useUpdatePlace } from "../../api/hooks";
import { Button, LinkButton } from "../../components/Button";
import { CopyButton } from "../../components/CopyButton";
import { Sheet } from "../../components/Sheet";
import { useI18n } from "../../i18n/context";
import { categoryLabel } from "../../lib/categories";
import { isComputer, isIOS } from "../../lib/device";
import { shortlistOf } from "../../lib/googleLists";
import { nameOf, whyOf } from "../../lib/localize";
import { googleMapsUrl, inMapsApp } from "../../lib/mapsLinks";
import { GuidedAdd } from "../guided/GuidedAdd";
import { useSummary } from "../notes/summary";
import { LinkListForm } from "./LinkListForm";

/** Saves places in Google Maps as one list (one per 20 places: Google's limit). Takes the
 * saved places' ids, or a way to get them (saving a video's places first). When some are
 * already in the user's linked Google Maps lists, asks first: only the new ones, or all
 * (a `complete` set, like a trip, is saved whole). Without ids, renders nothing where the
 * server has no Google Maps key; callers fall back to adding by hand. */
export function SaveToGoogleButton({
  ids,
  prepare,
  label,
  size,
  variant,
  disabled,
  into,
  complete,
  name,
}: {
  ids?: string[];
  prepare?: () => Promise<string[]>;
  label?: string;
  size?: "md" | "lg";
  variant?: "primary" | "secondary" | "plain" | "quiet";
  /** What it saves, for a screen reader, where several such buttons share one label. */
  name?: string;
  disabled?: boolean;
  /** A Google Maps list the user already has (and linked here): the places go into it,
   * not into a new list, whatever other list they are in. */
  into?: string;
  /** Every place, also those already in Google Maps lists: a trip's list holds the trip. */
  complete?: boolean;
}) {
  const { t } = useI18n();
  const enabled = useGoogleEnabled();
  const saved = usePlaces().data ?? [];
  const save = useSaveToMaps();
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState<{ result: SaveToMaps; local: boolean } | null>(null);
  const [failed, setFailed] = useState(false);
  const [guided, setGuided] = useState<string[]>([]);
  // Some of the places are in Google Maps lists already: the user picks what to save.
  const [asking, setAsking] = useState<{ all: string[]; fresh: string[] } | null>(null);
  // Without a key on the server, or when Google refuses it (its daily limit used up, say),
  // the places Google already knows by id are still a link away (its shortlist link needs
  // no key); the rest are added one by one.
  const byId = new Map(saved.map((p) => [p.id, p]));
  const placesOf = (placeIds: string[]) => placeIds.flatMap((id) => byId.get(id) ?? []);
  const keyless = (placeIds: string[]) => {
    const local = shortlistOf(placesOf(placeIds));
    if (local.links.length) setReady({ result: local, local: true });
    else setGuided(placeIds);
  };
  if (!enabled && !ids) return null;

  const send = async (placeIds: string[]) => {
    if (!enabled) return keyless(placeIds);
    try {
      setReady({ result: await save.mutateAsync(placeIds), local: false });
    } catch {
      keyless(placeIds);
    }
  };
  const working = async (work: () => Promise<void>) => {
    setBusy(true);
    setFailed(false);
    try {
      await work();
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };
  const run = () =>
    working(async () => {
      const placeIds = ids ?? (await prepare?.()) ?? [];
      if (!placeIds.length) return;
      const fresh = complete || into ? placeIds : placeIds.filter((id) => !byId.get(id)?.in_google);
      if (fresh.length < placeIds.length) setAsking({ all: placeIds, fresh });
      else await send(placeIds);
    });
  const choose = (placeIds: string[]) => {
    setAsking(null);
    return working(() => send(placeIds));
  };

  return (
    <>
      <Button
        size={size}
        variant={variant}
        disabled={disabled || busy || (ids !== undefined && ids.length === 0)}
        icon={<MapPinned className={size === "lg" ? "size-5" : "size-4"} aria-hidden />}
        onClick={run}
        aria-label={busy ? undefined : name}
      >
        {busy ? t.google.saving : (label ?? t.google.save)}
      </Button>
      {failed && <p className="text-[14px] text-pin">{t.errors.generic}</p>}
      <ListReady
        key={ready?.result.links[0]?.url ?? "none"}
        result={ready?.result ?? null}
        local={ready?.local ?? false}
        into={into}
        onClose={() => setReady(null)}
        onRest={(rest) => {
          setReady(null);
          setGuided(rest);
        }}
      />
      <OneByOne ids={guided} into={into} onClose={() => setGuided([])} />
      <OnlyNew asking={asking} onChoose={choose} onClose={() => setAsking(null)} />
    </>
  );
}

/** Some of the places are in the user's Google Maps lists already: save only the new ones
 * (the advised choice, a full button), or all of them (a quiet one)? When all are there
 * already, closing is the advised choice and saving them anyway the quiet one. */
function OnlyNew({
  asking,
  onChoose,
  onClose,
}: {
  asking: { all: string[]; fresh: string[] } | null;
  onChoose: (placeIds: string[]) => void;
  onClose: () => void;
}) {
  const { t } = useI18n();
  const all = asking?.all ?? [];
  const fresh = asking?.fresh ?? [];
  const inGoogle = all.length - fresh.length;
  return (
    <Sheet
      open={asking !== null}
      onClose={onClose}
      title={fresh.length ? t.google.someInGoogleTitle : t.google.allInGoogleTitle}
      closeLabel={t.guided.close}
    >
      <div className="space-y-5">
        <p className="text-[15px] text-secondary">
          {fresh.length
            ? t.google.someInGoogle(inGoogle, all.length)
            : t.google.allInGoogle(all.length)}
        </p>
        <div className="grid justify-items-center gap-3">
          {fresh.length > 0 ? (
            <Button size="lg" className="w-full" onClick={() => onChoose(fresh)}>
              {t.google.onlyNew(fresh.length)}
            </Button>
          ) : (
            <Button size="lg" className="w-full" onClick={onClose}>
              {t.guided.close}
            </Button>
          )}
          <Button variant="quiet" onClick={() => onChoose(all)}>
            {fresh.length ? t.google.saveAll(all.length) : t.google.saveAnyway(all.length)}
          </Button>
        </div>
      </div>
    </Sheet>
  );
}

/** Places to add to Google Maps one at a time: those Google gave no id yet. Read as they
 * are now, so an id Google has just given opens the place exactly. */
function OneByOne({ ids, into, onClose }: { ids: string[]; into?: string; onClose: () => void }) {
  const { t, lang } = useI18n();
  const summary = useSummary();
  const update = useUpdatePlace();
  const byId = new Map((usePlaces().data ?? []).map((p) => [p.id, p]));
  const places = ids.flatMap((id) => byId.get(id) ?? []);
  return (
    <GuidedAdd
      open={places.length > 0}
      onClose={onClose}
      how={into ? t.guided.howInto(into) : undefined}
      items={places.map((p) => ({
        key: p.id,
        name: nameOf(p, lang),
        place: categoryLabel(t.categories, p.category),
        why: whyOf(p, lang),
        mapsUrl: googleMapsUrl(p),
        note: summary(p),
      }))}
      onAdded={(item) => update.mutateAsync({ id: item.key, in_google: true })}
    />
  );
}

/** The list is ready in Google Maps: open it (and save it there), then link it back so
 * what is in it gets marked here by itself. */
function ListReady({
  result,
  local,
  into,
  onClose,
  onRest,
}: {
  result: SaveToMaps | null;
  into?: string;
  /** Made here without a key: the places left out were not looked for, only unknown. */
  local: boolean;
  onClose: () => void;
  onRest: (placeIds: string[]) => void;
}) {
  const { t } = useI18n();
  const names = new Map((usePlaces().data ?? []).map((p) => [p.id, p.name]));
  const links = result?.links ?? [];
  // Parts open in turn: the next one to open is the one to press.
  const [opened, setOpened] = useState(0);
  const next = Math.min(opened, links.length - 1);
  // On an iPhone, straight into the Google Maps app; on a computer, also the link to copy
  // and open on the phone.
  const [ios] = useState(isIOS);
  const [computer] = useState(isComputer);
  const missing = (result?.unresolved ?? []).map((id) => names.get(id)).filter(Boolean);

  return (
    <Sheet
      open={result !== null}
      onClose={onClose}
      title={links.length ? t.google.readyTitle : t.google.noneFound}
      closeLabel={t.guided.close}
    >
      <div className="space-y-5">
        {links.length > 0 && (
          <ol className="list-inside list-decimal space-y-1 text-[15px] text-secondary">
            <li>{t.google.steps.open}</li>
            <li>{t.google.steps.save}</li>
            <li>{into ? t.google.steps.pickInto(into) : t.google.steps.pick}</li>
          </ol>
        )}
        {links.length > 0 && <p className="text-[14px] text-secondary">{t.google.richPlaces}</p>}
        {links.length > 1 && (
          <p className="text-[15px] text-secondary">{into ? t.google.partsInto : t.google.parts}</p>
        )}
        <div className="grid gap-2">
          {links.map((link, i) => (
            <LinkButton
              key={link.url}
              href={ios ? inMapsApp(link.url) : link.url}
              newTab={!ios}
              variant={i === next ? "primary" : "secondary"}
              className="h-12 text-[17px]"
              icon={<ExternalLink className="size-5" aria-hidden />}
              onClick={() => setOpened((n) => Math.max(n, i + 1))}
            >
              {links.length > 1
                ? `${t.google.open} · ${t.google.part(i + 1, links.length, link.count)}`
                : t.google.open}
            </LinkButton>
          ))}
        </div>
        {ios && links.length > 0 && (
          <p className="text-[14px] text-secondary">
            {t.google.noApp}{" "}
            <a
              href={links[next]!.url}
              target="_blank"
              rel="noreferrer"
              className="font-medium text-action underline-offset-2 hover:underline"
            >
              {t.google.inBrowser}
            </a>
          </p>
        )}
        {computer && links.length > 0 && (
          // To send to the phone: the link itself, which the app there opens. The address
          // the browser here shows once the list is open is Google's page, which it refuses.
          <CopyButton
            text={links[next]!.url}
            label={t.google.copyLink}
            done={t.google.linkCopied}
          />
        )}
        {missing.length > 0 && (
          <div className="space-y-2 rounded-2xl bg-warning-soft px-4 py-3 text-[14px]">
            <p>
              {local ? t.google.notKnownYet(missing.length) : t.google.unresolved(missing.length)}{" "}
              {missing.join(", ")}
            </p>
            {local && (
              <Button variant="secondary" onClick={() => onRest(result?.unresolved ?? [])}>
                {t.google.oneByOne}
              </Button>
            )}
          </div>
        )}
        {links.length > 0 && !into && (
          <div className="space-y-2 border-t border-hairline pt-4">
            <p className="text-[14px] text-secondary">{t.google.linkHint}</p>
            <LinkListForm />
          </div>
        )}
      </div>
    </Sheet>
  );
}
