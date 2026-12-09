/** Every country, named in the app's language by the browser itself (Intl), so the list
 * is complete and needs no translation file. */

const NOT_COUNTRIES = new Set(["EU", "EZ", "UN", "QO", "XA", "XB", "ZZ"]);
const lists = new Map<string, { code: string; name: string }[]>();

export function allCountries(lang: string): { code: string; name: string }[] {
  const known = lists.get(lang);
  if (known) return known;
  const names = new Intl.DisplayNames([lang], { type: "region", fallback: "none" });
  const letters = Array.from({ length: 26 }, (_, i) => String.fromCharCode(65 + i));
  const countries = letters
    .flatMap((a) => letters.map((b) => a + b))
    .filter((code) => !NOT_COUNTRIES.has(code))
    .flatMap((code) => {
      const name = names.of(code);
      return name && name !== code ? [{ code, name }] : [];
    })
    .sort((x, y) => x.name.localeCompare(y.name, lang));
  lists.set(lang, countries);
  return countries;
}
