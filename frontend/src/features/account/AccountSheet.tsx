import { LogOut } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { useMe, useSignIn, useSignOut } from "../../api/hooks";
import { Button } from "../../components/Button";
import { Sheet } from "../../components/Sheet";
import { useI18n } from "../../i18n/context";
import { loadGoogleIdentity } from "../../lib/google";

export function Avatar({
  name,
  picture,
  className,
}: {
  name?: string | null;
  picture?: string | null;
  className?: string;
}) {
  return picture ? (
    <img
      src={picture}
      alt=""
      referrerPolicy="no-referrer"
      className={`${className} rounded-full object-cover`}
    />
  ) : (
    <span
      className={`${className} grid place-items-center rounded-full bg-action text-[13px] font-semibold text-action-ink`}
    >
      {(name ?? "?").slice(0, 1).toUpperCase()}
    </span>
  );
}

/** Sign in with Google when signed out; who you are and sign out when signed in. */
export function AccountSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useI18n();
  const me = useMe().data;
  return (
    <Sheet open={open} onClose={onClose} title={t.account.title} closeLabel={t.guided.close}>
      {me?.user ? <SignedIn onDone={onClose} /> : <SignInPanel onSignedIn={() => undefined} />}
    </Sheet>
  );
}

function SignedIn({ onDone }: { onDone: () => void }) {
  const { t } = useI18n();
  const user = useMe().data?.user;
  const signOut = useSignOut();
  if (!user) return null;
  return (
    <div className="space-y-5">
      <div className="flex items-center gap-3">
        <Avatar name={user.name} picture={user.picture} className="size-12" />
        <div className="min-w-0">
          <p className="truncate text-[17px] font-semibold">{user.name}</p>
          <p className="truncate text-[15px] text-secondary" dir="ltr">
            {user.email}
          </p>
        </div>
      </div>
      <Button
        variant="secondary"
        size="lg"
        className="w-full"
        icon={<LogOut className="size-4" aria-hidden />}
        disabled={signOut.isPending}
        onClick={() => signOut.mutate(undefined, { onSuccess: onDone })}
      >
        {t.account.signOut}
      </Button>
      {signOut.isError && (
        <p role="alert" className="text-sm text-pin">
          {t.errors.generic}
        </p>
      )}
    </div>
  );
}

export function SignInPanel({ onSignedIn, message }: { onSignedIn: () => void; message?: string }) {
  const { t, lang } = useI18n();
  const clientId = useMe().data?.google_client_id;
  const signIn = useSignIn();
  const button = useRef<HTMLDivElement>(null);
  const [unavailable, setUnavailable] = useState(false);
  const [moved, setMoved] = useState<number | null>(null);

  useEffect(() => {
    if (!clientId || !button.current) return;
    let cancelled = false;
    loadGoogleIdentity()
      .then((gis) => {
        if (cancelled || !button.current) return;
        gis.initialize({
          client_id: clientId,
          callback: ({ credential }) =>
            signIn.mutate(credential, {
              onSuccess: (result) => {
                setMoved(result.moved_places);
                onSignedIn();
              },
            }),
        });
        gis.renderButton(button.current, {
          theme: "outline",
          size: "large",
          shape: "pill",
          text: "continue_with",
          locale: lang,
          width: 300,
        });
      })
      .catch(() => setUnavailable(true));
    return () => {
      cancelled = true;
    };
    // signIn is stable enough; re-render the button only when the client or language changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clientId, lang]);

  if (!clientId) {
    return (
      <div className="space-y-3 text-center">
        <p className="text-[17px]">{message ?? t.account.why}</p>
        <p className="rounded-2xl bg-warning-soft px-4 py-3 text-[15px]">
          {t.account.notConfigured}
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4 text-center">
      <p className="text-[17px]">{message ?? t.account.why}</p>
      <div ref={button} className="flex min-h-11 justify-center" />
      {moved !== null && moved > 0 && (
        <p className="text-[15px] text-success">{t.account.moved(moved)}</p>
      )}
      {signIn.isError && <p className="text-[15px] text-pin">{t.account.failed}</p>}
      {unavailable && <p className="text-[15px] text-pin">{t.account.unavailable}</p>}
      <p className="text-[13px] text-secondary">{t.account.privacy}</p>
    </div>
  );
}
