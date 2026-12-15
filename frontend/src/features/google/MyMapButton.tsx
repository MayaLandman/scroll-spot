import { ExternalLink, Layers } from "lucide-react";
import { useState } from "react";

import { Button, LinkButton } from "../../components/Button";
import { InfoTip } from "../../components/InfoTip";
import { Sheet } from "../../components/Sheet";
import { useI18n } from "../../i18n/context";
import { myMap, type MyMapPin } from "../../lib/myMaps";

const MY_MAPS = "https://www.google.com/maps/d/";

/** Downloads places as a map for Google My Maps (each with its icon and colour, its why,
 * video and Google Maps link), then says how to import it. Google has no way for an app
 * to make the map itself; importing the file takes three clicks. */
export function MyMapButton({ title, pins }: { title: string; pins: MyMapPin[] }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  if (pins.length === 0) return null;

  const download = () => {
    const file = new Blob([myMap(title, pins)], { type: "application/vnd.google-earth.kml+xml" });
    const url = URL.createObjectURL(file);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${title.replace(/[\\/:*?"<>|]+/g, "").trim() || "ScrollSpot"}.kml`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    setOpen(true);
  };

  return (
    <>
      <Button
        variant="secondary"
        icon={<Layers className="size-4" aria-hidden />}
        onClick={download}
      >
        {t.myMaps.button}
      </Button>
      <Sheet
        open={open}
        onClose={() => setOpen(false)}
        title={t.myMaps.title}
        aside={<InfoTip about={t.myMaps.title}>{t.myMaps.hint}</InfoTip>}
        closeLabel={t.guided.close}
      >
        <div className="space-y-4 pb-2">
          <ol className="list-decimal space-y-2 ps-5 text-[16px] leading-snug">
            {t.myMaps.steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
          <LinkButton href={MY_MAPS} icon={<ExternalLink className="size-4" aria-hidden />}>
            {t.myMaps.open}
          </LinkButton>
        </div>
      </Sheet>
    </>
  );
}
