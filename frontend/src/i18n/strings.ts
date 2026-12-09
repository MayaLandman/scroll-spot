import { en } from "./en";
import { he } from "./he";

/** All interface text, one file per language. Keys are shared, so TypeScript catches
 * gaps, and the lint rule `scrollspot/no-literal-text` keeps text out of components. */
export const strings = { he, en };
export type Lang = keyof typeof strings;
export type { Strings } from "./he";
