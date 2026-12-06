import { createContext, useContext } from "react";

import type { Lang, Strings } from "./strings";

export interface I18n {
  lang: Lang;
  t: Strings;
  dir: "rtl" | "ltr";
  toggle: () => void;
}

export const Context = createContext<I18n | null>(null);

export function useI18n(): I18n {
  const value = useContext(Context);
  if (!value) throw new Error("useI18n outside I18nProvider");
  return value;
}
