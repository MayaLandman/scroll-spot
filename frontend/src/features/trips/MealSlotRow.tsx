import { Plus, Utensils } from "lucide-react";

import { useI18n } from "../../i18n/context";
import { clock } from "../../lib/hours";
import type { MealSlot } from "../../lib/itinerary";

/** Time the preview leaves for a meal, and a way to find a place for it nearby. */
export function MealSlotRow({
  slot,
  disabled,
  onChoose,
}: {
  slot: MealSlot;
  disabled: boolean;
  onChoose: () => void;
}) {
  const { t } = useI18n();
  return (
    <li className="flex gap-3 pb-3 pt-3 first:pt-0">
      <span className="grid size-7 shrink-0 place-items-center rounded-full bg-soft text-secondary">
        <Utensils className="size-3.5" aria-hidden />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline justify-between gap-x-2">
          <span className="text-[17px] font-bold text-secondary">
            {t.planner.mealNames[slot.meal]}
          </span>
          <bdi dir="ltr" className="text-[15px] font-bold tabular-nums text-secondary">
            {clock(slot.start)}–{clock(slot.end)}
          </bdi>
        </div>
        <button
          type="button"
          disabled={disabled}
          onClick={onChoose}
          className="inline-flex min-h-9 items-center gap-1.5 text-[15px] font-semibold text-accent hover:underline disabled:opacity-50"
        >
          <Plus className="size-4" aria-hidden />
          {t.planner.chooseMeal}
        </button>
      </div>
    </li>
  );
}
