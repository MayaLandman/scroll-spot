/** The device the app runs on, as far as it decides where a link opens. */

/** An iPhone or iPad (an iPad asks for the desktop site, as a Mac with a touch screen). */
export function isIOS(nav: Navigator = navigator): boolean {
  return (
    /iPad|iPhone|iPod/.test(nav.userAgent) ||
    (nav.platform === "MacIntel" && nav.maxTouchPoints > 1)
  );
}

/** A computer: a mouse or trackpad to point with, and no phone's apps to open links in. */
export function isComputer(nav: Navigator = navigator): boolean {
  return (
    !isIOS(nav) &&
    !/Android/i.test(nav.userAgent) &&
    typeof matchMedia === "function" &&
    matchMedia("(pointer: fine)").matches
  );
}
