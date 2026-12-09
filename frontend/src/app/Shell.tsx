import { clsx } from "clsx";
import { Bookmark, Search } from "lucide-react";
import { NavLink, Outlet } from "react-router";

import { useCallback, useState } from "react";

import { useHealth, useMe, usePlaces } from "../api/hooks";
import { AccountSheet, Avatar } from "../features/account/AccountSheet";
import { OpenAccountContext } from "../features/account/openAccount";
import { useI18n } from "../i18n/context";
import { Logo } from "./Logo";

/** Top bar on every screen; tabs sit in the top bar on wide screens and in a bottom
 * tab bar on phones, where thumbs reach them. */
export function Shell() {
  const { t, toggle } = useI18n();
  const count = usePlaces().data?.length ?? 0;
  const demo = useHealth().data?.demo ?? false;
  const me = useMe().data;
  const [account, setAccount] = useState(false);
  const openAccount = useCallback(() => setAccount(true), []);
  const tabs = [
    { to: "/", label: t.tabs.analyze, icon: Search, end: true },
    { to: "/lists", label: t.tabs.lists, icon: Bookmark, badge: count },
  ];

  return (
    <div className="min-h-dvh pb-24 sm:pb-12">
      <header className="sticky top-0 z-30 border-b border-hairline bg-canvas/85 backdrop-blur-xl">
        {/* One fixed layout in both languages, so switching language doesn't move the bar. */}
        <div
          dir="rtl"
          className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-6 px-5"
        >
          <NavLink
            to="/"
            className="flex items-center gap-2.5 font-[family-name:var(--font-display)] text-[22px] font-semibold"
            dir="ltr"
          >
            <Logo className="size-9" />
            {t.brand}
          </NavLink>
          <nav className="hidden items-center gap-1 sm:flex">
            {tabs.map((tab) => (
              <NavLink
                key={tab.to}
                to={tab.to}
                end={tab.end}
                className={({ isActive }) =>
                  clsx(
                    "relative px-3 py-2 text-[16px] font-semibold transition-colors",
                    isActive
                      ? "text-ink after:absolute after:inset-x-3 after:-bottom-[13px] after:h-[3px] after:rounded-full after:bg-accent"
                      : "text-secondary hover:text-ink",
                  )
                }
              >
                {tab.label}
              </NavLink>
            ))}
          </nav>
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={toggle}
              className="text-[15px] font-semibold text-secondary hover:text-ink"
            >
              {t.language}
            </button>
            {me &&
              (me.user ? (
                <button
                  type="button"
                  onClick={() => setAccount(true)}
                  aria-label={t.account.title}
                  className="rounded-full"
                >
                  <Avatar name={me.user.name} picture={me.user.picture} className="size-9" />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => setAccount(true)}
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

      <main className="mx-auto max-w-6xl px-5">
        <OpenAccountContext.Provider value={openAccount}>
          <Outlet />
        </OpenAccountContext.Provider>
      </main>
      <AccountSheet open={account} onClose={() => setAccount(false)} />

      <nav className="fixed inset-x-0 bottom-0 z-30 border-t border-hairline bg-canvas/90 pb-[env(safe-area-inset-bottom)] backdrop-blur-xl sm:hidden">
        <div dir="rtl" className="grid grid-cols-2">
          {tabs.map(({ to, label, icon: Icon, end, badge }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                clsx(
                  "flex flex-col items-center gap-0.5 pb-1.5 pt-2 text-[12px] font-semibold",
                  isActive ? "text-accent" : "text-tertiary",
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
