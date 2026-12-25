import { useI18n } from "../i18n/context";
import { Button } from "./Button";
import { Skeleton } from "./Skeleton";

/** A failed request must never look like an empty library. */
export function QueryFeedback({ onRetry }: { onRetry?: () => void }) {
  const { t } = useI18n();
  return (
    <div className="mx-auto max-w-xl space-y-4 py-16" role={onRetry ? "alert" : "status"}>
      <p className="text-center text-secondary">{onRetry ? t.errors.generic : t.errors.loading}</p>
      {onRetry ? (
        <div className="flex justify-center">
          <Button onClick={onRetry}>{t.result.tryAgain}</Button>
        </div>
      ) : (
        <>
          <Skeleton className="h-10 w-1/2" />
          <Skeleton className="h-28 w-full rounded-3xl" />
        </>
      )}
    </div>
  );
}
