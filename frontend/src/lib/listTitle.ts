import type { LinkedList } from "../api/google";
import { inLanguage } from "./localize";

/** Whether a linked list goes by a name: its title in any language the app has it in
 * holds what was typed ("איטל", "ital" both find "מסעדות איטלקיות"). */
export function listNamed(list: LinkedList["list"], typed: string): boolean {
  const q = typed.normalize("NFKC").toLocaleLowerCase().trim();
  return [list.title, ...Object.values(list.titles)].some((title) =>
    title.normalize("NFKC").toLocaleLowerCase().includes(q),
  );
}

/** A linked list's title in the reader's language: as it is, or as the server put it in
 * it ("מסעדות איטלקיות": "Italian restaurants"), or as it is if not put yet. */
export function listTitle(list: LinkedList["list"], lang: string): string {
  return inLanguage(list.title, lang) ? list.title : (list.titles[lang] ?? list.title);
}
