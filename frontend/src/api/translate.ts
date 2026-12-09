import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { api, unwrap } from "./client";
import { keys } from "./hooks";

/** Everything saved follows the app's language: on each language (once per visit), the
 * server translates what isn't in it yet, and the lists and history are fetched again. */
export function useTranslateSaved(lang: string) {
  const client = useQueryClient();
  const asked = useRef(new Set<string>());
  const translate = useMutation({
    mutationFn: async (language: string) =>
      unwrap(await api.POST("/api/translate", { body: { language } })),
    onSuccess: (done) => {
      if (done.places) void client.invalidateQueries({ queryKey: keys.places });
      if (done.jobs) void client.invalidateQueries({ queryKey: keys.jobs });
    },
  });
  const { mutate } = translate;
  useEffect(() => {
    if (asked.current.has(lang)) return;
    asked.current.add(lang);
    mutate(lang);
  }, [lang, mutate]);
}
