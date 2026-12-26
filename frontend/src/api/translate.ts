import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import type { Lang } from "../i18n/strings";
import { api, unwrap } from "./client";
import { keys, usePlaces } from "./hooks";
import { tripKeys } from "./trips";

/** Everything saved follows the app's language: on each language, and again whenever
 * places are added, the server translates what isn't in it yet, and the lists, history
 * and trips are fetched again. English is asked for too, whatever the language: cities
 * are grouped by their English name, so "Roma" from a map and "Rome" from a video land
 * in one list. */
export function useTranslateSaved(lang: Lang) {
  const client = useQueryClient();
  const asked = useRef(new Set<string>());
  const places = usePlaces().data;
  // What is saved, in short: a new place or a renamed town changes it, a translation
  // arriving doesn't.
  const saved = (places ?? [])
    .map((p) => `${p.id}:${p.city ?? ""}`)
    .sort()
    .join(",");
  const translate = useMutation({
    mutationFn: async (language: Lang) =>
      unwrap(await api.POST("/api/translate", { body: { language } })),
    onSuccess: (done) => {
      if (done.places) void client.invalidateQueries({ queryKey: keys.places });
      if (done.jobs) void client.invalidateQueries({ queryKey: keys.jobs });
      if (done.trips) void client.invalidateQueries({ queryKey: tripKeys.trips });
    },
  });
  const { mutate } = translate;
  useEffect(() => {
    // A moment's wait, so saving several places asks once.
    const wait = setTimeout(() => {
      for (const language of new Set<Lang>([lang, "en"])) {
        const key = `${language}|${saved}`;
        if (asked.current.has(key)) continue;
        asked.current.add(key);
        mutate(language);
      }
    }, 800);
    return () => clearTimeout(wait);
  }, [lang, saved, mutate]);
}
