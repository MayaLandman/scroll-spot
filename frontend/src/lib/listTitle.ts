import type { LinkedList } from "../api/google";
import { inLanguage } from "./localize";

/** A linked list's title in the reader's language: as it is, or as the server put it in
 * it ("מסעדות איטלקיות": "Italian restaurants"), or as it is if not put yet. */
export function listTitle(list: LinkedList["list"], lang: string): string {
  return inLanguage(list.title, lang) ? list.title : (list.titles[lang] ?? list.title);
}
