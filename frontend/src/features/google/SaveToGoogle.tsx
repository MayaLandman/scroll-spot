import { ExternalLink, MapPinned } from "lucide-react";

import { useState } from "react";

import { useSaveToMaps, useGoogleEnabled, type SaveToMaps } from "../../api/google";
import { usePlaces, useUpdatePlace } from "../../api/hooks";
import { Button, LinkButton } from "../../components/Button";
import { Sheet } from "../../components/Sheet";
import { useI18n } from "../../i18n/context";
import { categoryLabel } from "../../lib/categories";
import { shortlistOf, shortlistWorks } from "../../lib/googleLists";
import { nameOf, whyOf } from "../../lib/localize";
import { googleMapsUrl } from "../../lib/mapsLinks";
import { placeNote } from "../../lib/places";
import { GuidedAdd } from "../guided/GuidedAdd";
import { LinkListForm } from "./LinkListForm";

/** Saves places in Google Maps as one list (one per 20 places: Google's limit), or one by
 * one where Google's list link doesn't open (iPhone). Takes the saved places' ids, or a way
 * to get them (saving a video's places first). Without ids, renders nothing where the
 * server has no Google Maps key; callers fall back to adding by hand. */
export function SaveToGoogleButton({
  ids,
  prepare,
  label,
  size,
  variant,
  disabled,
  into,
}: {
  ids?: string[];
  prepare?: () => Promise<string[]>;
  label?: string;
  size?: "md" | "lg";
  variant?: "primary" | "secondary" | "plain";
  disabled?: boolean;
  /** A Google Maps list the user already has (and linked here): the places go into it,
   * not into a new list. */
  into?: string;
}) {
  const { t } = useI18n();
  const enabled = useGoogleEnabled();
  const saved = usePlaces().data ?? [];
  const save = useSaveToMaps();
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState<{ result: SaveToMaps; local: boolean } | null>(null);
  const [failed, setFailed] = useState(false);
  const [guided, setGuided] = useState<string[]>([]);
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
  const oneAtATime = !shortlistWorks();
  if (!enabled && !ids) return null;

  const run = async () => {
    setBusy(true);
    setFailed(false);
    try {
      const placeIds = ids ?? (await prepare?.()) ?? [];
      if (!placeIds.length) return;
      if (oneAtATime) {
        // Google's ids first, where the server can find them: each place opens exactly.
        if (enabled) await save.mutateAsync(placeIds).catch(() => undefined);
        return setGuided(placeIds);
      }
      if (!enabled) return keyless(placeIds);
      try {
        setReady({ result: await save.mutateAsync(placeIds), local: false });
      } catch {
        keyless(placeIds);
      }
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <Button
        size={size}
        variant={variant}
        disabled={disabled || busy || (ids !== undefined && ids.length === 0)}
        icon={<MapPinned className={size === "lg" ? "size-5" : "size-4"} aria-hidden />}
        onClick={run}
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
      <OneByOne
        ids={guided}
        into={into}
        lead={oneAtATime ? t.google.oneAtATime : undefined}
        onClose={() => setGuided([])}
      />
    </>
  );
}

/** Places to add to Google Maps one at a time: all of them where its list link doesn't
 * open, otherwise those Google gave no id yet. Read as they are now, so ids Google has
 * just given open each place exactly. */
function OneByOne({
  ids,
  into,
  lead,
  onClose,
}: {
  ids: string[];
  into?: string;
  lead?: string;
  onClose: () => void;
}) {
  const { t, lang } = useI18n();
  const update = useUpdatePlace();
  const byId = new Map((usePlaces().data ?? []).map((p) => [p.id, p]));
  const places = ids.flatMap((id) => byId.get(id) ?? []);
  return (
    <GuidedAdd
      open={places.length > 0}
      onClose={onClose}
      lead={lead}
      how={into ? t.guided.howInto(into) : undefined}
      items={places.map((p) => ({
        key: p.id,
        name: nameOf(p, lang),
        place: categoryLabel(t.categories, p.category),
        why: whyOf(p, lang),
        mapsUrl: googleMapsUrl(p),
        note: placeNote(whyOf(p, lang), p.sources[0]),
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
          <p className="text-[15px] text-secondary">
            {into ? t.google.readyInto(into) : t.google.readyBody}
          </p>
        )}
        {links.length > 1 && (
          <p className="text-[15px] text-secondary">{into ? t.google.partsInto : t.google.parts}</p>
        )}
        <div className="grid gap-2">
          {links.map((link, i) => (
            <LinkButton
              key={link.url}
              href={link.url}
              variant={i === Math.min(opened, links.length - 1) ? "primary" : "secondary"}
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
