import { clsx } from "clsx";
import { Bookmark, Search } from "lucide-react";
import { NavLink, Outlet } from "react-router";

import { useState } from "react";

import { useHealth, useMe, usePlaces } from "../api/hooks";
import { AccountSheet, Avatar } from "../features/account/AccountSheet";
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
  const tabs = [
    { to: "/", label: t.tabs.analyze, icon: Search, end: true },
    { to: "/lists", label: t.tabs.lists, icon: Bookmark, badge: count },
  ];

  return (
    <div className="min-h-dvh pb-24 sm:pb-12">
      <header className="sticky top-0 z-30 border-b border-hairline/60 bg-canvas/80 backdrop-blur-xl backdrop-saturate-150">
        <div className="mx-auto flex h-12 max-w-3xl items-center justify-between px-5">
          <NavLink to="/" className="flex items-center gap-2 text-[17px] font-semibold" dir="ltr">
            <Logo className="size-6" />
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
                    "rounded-full px-3 py-1 text-[15px]",
                    isActive ? "bg-surface font-medium text-ink" : "text-secondary hover:text-ink",
                  )
                }
              >
                {tab.label}
              </NavLink>
            ))}
          </nav>
          <div className="flex items-center gap-3">
            <button type="button" onClick={toggle} className="text-[15px] text-action">
              {t.language}
            </button>
            {me?.sign_in_enabled &&
              (me.user ? (
                <button
                  type="button"
                  onClick={() => setAccount(true)}
                  aria-label={t.account.title}
                  className="rounded-full"
                >
                  <Avatar name={me.user.name} picture={me.user.picture} className="size-7" />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => setAccount(true)}
                  className="h-7 rounded-full bg-action px-3 text-[13px] font-semibold text-action-ink"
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

      <main className="mx-auto max-w-3xl px-5">
        <Outlet />
      </main>
      <AccountSheet open={account} onClose={() => setAccount(false)} />

      <nav className="fixed inset-x-0 bottom-0 z-30 border-t border-hairline/60 bg-canvas/85 pb-[env(safe-area-inset-bottom)] backdrop-blur-xl backdrop-saturate-150 sm:hidden">
        <div className="grid grid-cols-2">
          {tabs.map(({ to, label, icon: Icon, end, badge }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                clsx(
                  "flex flex-col items-center gap-0.5 pb-1.5 pt-2 text-[11px] font-medium",
                  isActive ? "text-action" : "text-secondary",
                )
              }
            >
              <span className="relative">
                <Icon className="size-6" strokeWidth={1.8} aria-hidden />
                {!!badge && (
                  <span className="absolute -end-2.5 -top-1 min-w-4 rounded-full bg-pin px-1 text-[10px] leading-4 text-white">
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
