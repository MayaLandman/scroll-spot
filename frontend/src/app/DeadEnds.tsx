import { Link } from "react-router";

import { Button } from "../components/Button";
import { EmptyState } from "../components/EmptyState";
import { useI18n } from "../i18n/context";
import { usePageTitle } from "../lib/pageTitle";

/** The way back to the home screen, from a page with nothing else to offer. */
export function HomeLink() {
  const { t } = useI18n();
  return (
    <Link
      to="/"
      className="inline-flex h-12 items-center rounded-full bg-accent px-6 font-semibold text-accent-ink hover:brightness-105"
    >
      {t.deadEnd.home}
    </Link>
  );
}

/** An address the app doesn't have: an old link, or a mistyped one. */
export function NotFoundPage() {
  const { t } = useI18n();
  usePageTitle(t.deadEnd.notFound);
  return (
    <EmptyState title={t.deadEnd.notFound}>
      <HomeLink />
    </EmptyState>
  );
}

/** A page that broke while drawing. The bar and the tabs around it keep working. */
export function BrokenPage() {
  const { t } = useI18n();
  usePageTitle(t.deadEnd.broken);
  return (
    <div role="alert">
      <EmptyState title={t.deadEnd.broken} body={t.deadEnd.brokenBody}>
        <Button size="lg" onClick={() => window.location.reload()}>
          {t.deadEnd.reload}
        </Button>
      </EmptyState>
    </div>
  );
}
