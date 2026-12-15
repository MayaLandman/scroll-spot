/** Names in the reader's alphabet's order (א-ב in Hebrew, A-Z in English), numbers by
 * their value ("2" before "10"), case and accents aside. */
export function byName(lang: string): (a: string, b: string) => number {
  return new Intl.Collator(lang, { sensitivity: "base", numeric: true }).compare;
}
