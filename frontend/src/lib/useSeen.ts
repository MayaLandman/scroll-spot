import { useEffect, useState, type RefObject } from "react";

/** Whether an element has come into view (and stays so once it has): for what is worth
 * asking for only when it is seen. Where the browser can't tell, it counts as seen. */
export function useSeen(ref: RefObject<Element | null>, margin = "200px"): boolean {
  const [seen, setSeen] = useState(() => typeof IntersectionObserver === "undefined");
  useEffect(() => {
    const el = ref.current;
    if (seen || !el) return;
    const watch = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting) setSeen(true);
      },
      { rootMargin: margin },
    );
    watch.observe(el);
    return () => watch.disconnect();
  }, [ref, seen, margin]);
  return seen;
}
