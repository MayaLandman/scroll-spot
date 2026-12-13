import type { ReactNode } from "react";

const SLOT = "\u0000";

/** A sentence from the strings with an element in its place: the words around it stay
 * the sentence's, in either language's order ("נשמר מתוך הרשימה ״<a>…</a>״ בגוגל מפות"). */
export function around(sentence: (slot: string) => string, element: ReactNode): ReactNode {
  const [before, after = ""] = sentence(SLOT).split(SLOT);
  return (
    <>
      {before}
      {element}
      {after}
    </>
  );
}
