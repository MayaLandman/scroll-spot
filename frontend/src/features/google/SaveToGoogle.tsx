import { ExternalLink, MapPinned } from "lucide-react";

import { useState } from "react";

import { useSaveToMaps, useGoogleEnabled, type SaveToMaps } from "../../api/google";
import { usePlaces } from "../../api/hooks";
import { Button, LinkButton } from "../../components/Button";
import { Sheet } from "../../components/Sheet";
import { useI18n } from "../../i18n/context";
import { shortlistOf } from "../../lib/googleLists";
import { LinkListForm } from "./LinkListForm";

/** Saves places in Google Maps as one list (one per 20 places: Google's limit). Takes the
 * saved places' ids, or a way to get them (saving a video's places first). Renders
 * nothing where the server has no Google Maps key; callers fall back to adding by hand. */
export function SaveToGoogleButton({
  ids,
  prepare,
  label,
  size,
  variant,
  disabled,
}: {
  ids?: string[];
  prepare?: () => Promise<string[]>;
  label?: string;
  size?: "md" | "lg";
  variant?: "primary" | "secondary" | "plain";
  disabled?: boolean;
}) {
  const { t } = useI18n();
  const enabled = useGoogleEnabled();
  const saved = usePlaces().data ?? [];
  const save = useSaveToMaps();
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState<SaveToMaps | null>(null);
  const [failed, setFailed] = useState(false);
  // Without a key on the server, the places Google already knows by id are still a link
  // away (its shortlist link needs no key); with none of those, there is nothing to offer.
  const byId = new Map(saved.map((p) => [p.id, p]));
  const local = (placeIds: string[]) => shortlistOf(placeIds.flatMap((id) => byId.get(id) ?? []));
  if (!enabled && (!ids || local(ids).links.length === 0)) return null;

  const run = async () => {
    setBusy(true);
    setFailed(false);
    try {
      const placeIds = ids ?? (await prepare?.()) ?? [];
      if (placeIds.length) setReady(enabled ? await save.mutateAsync(placeIds) : local(placeIds));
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
      <ListReady result={ready} onClose={() => setReady(null)} />
    </>
  );
}

/** The list is ready in Google Maps: open it (and save it there), then link it back so
 * what is in it gets marked here by itself. */
function ListReady({ result, onClose }: { result: SaveToMaps | null; onClose: () => void }) {
  const { t } = useI18n();
  const names = new Map((usePlaces().data ?? []).map((p) => [p.id, p.name]));
  const links = result?.links ?? [];
  const missing = (result?.unresolved ?? []).map((id) => names.get(id)).filter(Boolean);

  return (
    <Sheet
      open={result !== null}
      onClose={onClose}
      title={links.length ? t.google.readyTitle : t.google.noneFound}
      closeLabel={t.guided.close}
    >
      <div className="space-y-5">
        {links.length > 0 && <p className="text-[15px] text-secondary">{t.google.readyBody}</p>}
        <div className="grid gap-2">
          {links.map((link, i) => (
            <LinkButton
              key={link.url}
              href={link.url}
              variant={i === 0 ? "primary" : "secondary"}
              className="h-12 text-[17px]"
              icon={<ExternalLink className="size-5" aria-hidden />}
            >
              {links.length > 1
                ? `${t.google.open} · ${t.google.part(i + 1, links.length, link.place_ids.length)}`
                : t.google.open}
            </LinkButton>
          ))}
        </div>
        {missing.length > 0 && (
          <p className="rounded-2xl bg-warning-soft px-4 py-3 text-[14px]">
            {t.google.unresolved(missing.length)} {missing.join(", ")}
          </p>
        )}
        {links.length > 0 && (
          <div className="space-y-2 border-t border-hairline pt-4">
            <p className="text-[14px] text-secondary">{t.google.linkHint}</p>
            <LinkListForm />
          </div>
        )}
      </div>
    </Sheet>
  );
}
