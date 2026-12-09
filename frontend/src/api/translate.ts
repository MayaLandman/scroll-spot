import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { api, unwrap } from "./client";
import { keys } from "./hooks";
import { tripKeys } from "./trips";

/** Everything saved follows the app's language: on each language (once per visit), the
 * server translates what isn't in it yet, and the lists, history and trips are fetched
 * again. English is asked for too, whatever the language: cities are grouped by their
 * English name, so "Roma" from a map and "Rome" from a video land in one list. */
export function useTranslateSaved(lang: string) {
  const client = useQueryClient();
  const asked = useRef(new Set<string>());
  const translate = useMutation({
    mutationFn: async (language: string) =>
      unwrap(await api.POST("/api/translate", { body: { language } })),
    onSuccess: (done) => {
      if (done.places) void client.invalidateQueries({ queryKey: keys.places });
      if (done.jobs) void client.invalidateQueries({ queryKey: keys.jobs });
      if (done.trips) void client.invalidateQueries({ queryKey: tripKeys.trips });
    },
  });
  const { mutate } = translate;
  useEffect(() => {
    for (const language of new Set([lang, "en"])) {
      if (asked.current.has(language)) continue;
      asked.current.add(language);
      mutate(language);
    }
  }, [lang, mutate]);
}
