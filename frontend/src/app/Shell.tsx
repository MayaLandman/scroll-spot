import { clsx } from "clsx";
import { Bookmark, Globe, Luggage, Search } from "lucide-react";
import { NavLink, Outlet, useLocation, useMatches, useNavigationType } from "react-router";

import { useCallback, useLayoutEffect, useRef, useState } from "react";

import { useHealth, useMe, usePlaces } from "../api/hooks";
import { useTranslateSaved } from "../api/translate";
import { AccountSheet, Avatar } from "../features/account/AccountSheet";
import { OpenAccountContext } from "../features/account/openAccount";
import { SearchBar } from "../features/search/SearchBar";
import { useI18n } from "../i18n/context";
import { Logo, Wordmark } from "./Logo";

/** Pages that lay out the full window themselves (a list beside a map) say so in their
 * route's handle. */
export interface RouteHandle {
  wide?: boolean;
}

const toTop = () => window.scrollTo({ top: 0 });

/** The top bar on every screen: the mark and name (home), the tabs, a field that finds a
 * video's places or a saved one, and the account. On phones the tabs move to a bottom
 * bar, where thumbs reach them. */
export function Shell() {
  const { t, toggle, lang } = useI18n();
  useTranslateSaved(lang);
  const count = usePlaces().data?.length ?? 0;
  const demo = useHealth().data?.demo ?? false;
  const me = useMe().data;
  const location = useLocation();
  const navigation = useNavigationType();
  const previousPath = useRef(location.pathname);
  // Open new pages above the fold. Keep the position when filtering or going back.
  useLayoutEffect(() => {
    if (navigation === "PUSH" && previousPath.current !== location.pathname) toTop();
    previousPath.current = location.pathname;
  }, [location.pathname, navigation]);
  const home = location.pathname === "/" && !new URLSearchParams(location.search).has("job");
  const wide = useMatches().some((m) => (m.handle as RouteHandle | undefined)?.wide);
  const [account, setAccount] = useState(false);
  const openAccount = useCallback(() => setAccount(true), []);
  const tabs = [
    { to: "/", label: t.tabs.analyze, icon: Search, end: true },
    { to: "/lists", label: t.tabs.lists, icon: Bookmark, badge: count },
    { to: "/trips", label: t.tabs.trips, icon: Luggage },
  ];

  return (
    <div className={clsx("min-h-dvh", wide ? "pb-16 sm:pb-0" : "pb-24 sm:pb-12")}>
      <header className="sticky top-0 z-30 border-b border-hairline bg-surface/90 backdrop-blur-xl">
        {/* One fixed layout in both languages, so switching language doesn't move the bar. */}
        <div dir="rtl" className="mx-auto flex h-16 max-w-6xl items-center gap-5 px-5">
          {/* The mark stands to the right of the name, at the bar's edge, in both languages. */}
          <NavLink
            to="/"
            onClick={toTop}
            aria-label={t.brand}
            className="flex min-h-11 min-w-11 shrink-0 items-center justify-center gap-2"
          >
            <Logo className="size-9" />
            {!home && (
              <span className="text-[22px] tracking-tight">
                <Wordmark name={t.brand} />
              </span>
            )}
          </NavLink>
          <nav className="hidden items-center gap-1 sm:flex">
            {tabs.map((tab) => (
              <NavLink
                key={tab.to}
                to={tab.to}
                end={tab.end}
                onClick={toTop}
                className={({ isActive }) =>
                  clsx(
                    "flex h-9 items-center gap-1.5 rounded-full px-3.5 text-[15px] font-semibold transition-colors",
                    isActive ? "bg-accent-soft text-accent" : "text-secondary hover:text-ink",
                  )
                }
              >
                {tab.label}
                {!!tab.badge && (
                  <span className="min-w-5 rounded-full bg-accent-soft px-1.5 text-center text-[12px] leading-5 text-accent">
                    {tab.badge}
                  </span>
                )}
              </NavLink>
            ))}
          </nav>
          <div className="ms-auto flex items-center gap-2">
            {!home && <SearchBar className="hidden lg:block lg:w-80" />}
            <button
              type="button"
              onClick={toggle}
              className="flex h-9 items-center gap-1.5 rounded-full px-3 text-[15px] font-semibold text-secondary transition-colors hover:bg-soft hover:text-ink"
            >
              <Globe className="size-4" aria-hidden />
              {t.language}
            </button>
            {me?.sign_in_enabled &&
              (me.user ? (
                <button
                  type="button"
                  onClick={openAccount}
                  aria-label={t.account.title}
                  className="rounded-full"
                >
                  <Avatar name={me.user.name} picture={me.user.picture} className="size-9" />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={openAccount}
                  className="h-9 rounded-full bg-accent px-4 text-[15px] font-semibold text-accent-ink"
                >
                  {t.account.signIn}
                </button>
              ))}
          </div>
        </div>
        {demo && (
          <p
            role="status"
            className="bg-warning-soft px-5 py-1.5 text-center text-[13px] font-medium"
          >
            {t.demo}
          </p>
        )}
      </header>

      <main className={clsx(!wide && "mx-auto max-w-6xl px-5")}>
        <OpenAccountContext.Provider value={openAccount}>
          <Outlet />
        </OpenAccountContext.Provider>
      </main>
      <AccountSheet open={account} onClose={() => setAccount(false)} />

      <nav className="fixed inset-x-0 bottom-0 z-30 border-t border-hairline bg-surface/90 pb-[env(safe-area-inset-bottom)] backdrop-blur-xl sm:hidden">
        <div dir="rtl" className="grid grid-cols-3">
          {tabs.map(({ to, label, icon: Icon, end, badge }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={toTop}
              className={({ isActive }) =>
                clsx(
                  "flex flex-col items-center gap-0.5 pb-1.5 pt-2 text-[12px] font-semibold",
                  isActive ? "text-accent font-bold bg-accent-soft rounded-2xl" : "text-tertiary",
                )
              }
            >
              <span className="relative">
                <Icon className="size-6" strokeWidth={1.8} aria-hidden />
                {!!badge && (
                  <span className="absolute -end-2.5 -top-1 min-w-4 rounded-full bg-accent px-1 text-[10px] leading-4 text-accent-ink">
                    {badge}
                  </span>
                )}
              </span>
              {label}
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}
