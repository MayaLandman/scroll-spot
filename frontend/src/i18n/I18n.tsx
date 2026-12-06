import { useEffect, useMemo, useState, type ReactNode } from "react";

import { Context, type I18n } from "./context";
import { strings, type Lang } from "./strings";

const STORAGE_KEY = "scrollspot.lang";

function initialLang(): Lang {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "he" || saved === "en") return saved;
  } catch {
    // storage can be unavailable (private mode); fall through
  }
  return "he"; // Hebrew first; the header switch changes it
}

export function I18nProvider({ children, lang: forced }: { children: ReactNode; lang?: Lang }) {
  const [lang, setLang] = useState<Lang>(forced ?? initialLang);
  const dir = lang === "he" ? "rtl" : "ltr";

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = dir;
    try {
      localStorage.setItem(STORAGE_KEY, lang);
    } catch {
      // ignore
    }
  }, [lang, dir]);

  const value = useMemo(
    () => ({
      lang,
      dir,
      t: strings[lang],
      toggle: () => setLang((l) => (l === "he" ? "en" : "he")),
    }),
    [lang, dir],
  ) satisfies I18n;
  return <Context.Provider value={value}>{children}</Context.Provider>;
}
