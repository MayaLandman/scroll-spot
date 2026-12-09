import {
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
  type DragOverEvent,
} from "@dnd-kit/core";
import { sortableKeyboardCoordinates } from "@dnd-kit/sortable";
import { useMemo, useState } from "react";

import { useTripChanges, type TripDetail } from "../../api/trips";
import {
  layoutOf,
  moveStop,
  planOf,
  sectionKey,
  sectionOf,
  stopsIn,
  type Plan,
  type SectionKey,
} from "../../lib/trips";

function layoutChanged(a: Plan, b: Plan): boolean {
  const ids = (p: Plan) =>
    JSON.stringify([p.shortlist, ...p.days].map((s) => s.map((x) => x.stop.id)));
  return ids(a) !== ids(b);
}

/** The plan, and dragging its stops within and between sections. While a stop is
 * dragged the plan on screen runs ahead of the server's; dropping stores the new layout. */
export function usePlanDrag(trip: TripDetail) {
  const { arrange } = useTripChanges(trip.id);
  const saved = useMemo(() => planOf(trip), [trip]);
  const [dragging, setDragging] = useState<Plan | null>(null);
  const plan = dragging ?? saved;
  const store = (next: Plan) => arrange.mutate(layoutOf(next, trip));

  const where = (id: string | number | undefined): SectionKey | null =>
    id === undefined ? null : (sectionKey(String(id)) ?? sectionOf(plan, String(id)));

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 4 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  return {
    plan,
    /** Moves a stop to the end of a section (the row's "move to" menu). */
    move: (stopId: string, to: SectionKey) => store(moveStop(plan, stopId, to, Infinity)),
    dnd: {
      sensors,
      onDragStart: () => setDragging(saved),
      onDragOver: ({ active, over }: DragOverEvent) => {
        const from = where(active.id);
        const to = where(over?.id);
        if (from === null || to === null || from === to) return;
        const target = stopsIn(plan, to);
        const index = target.findIndex((s) => s.stop.id === over?.id);
        setDragging(moveStop(plan, String(active.id), to, index < 0 ? target.length : index));
      },
      onDragEnd: ({ active, over }: DragEndEvent) => {
        const to = where(over?.id);
        let next = plan;
        if (to !== null && over && over.id !== active.id) {
          const index = stopsIn(plan, to).findIndex((s) => s.stop.id === over.id);
          if (index >= 0) next = moveStop(plan, String(active.id), to, index);
        }
        setDragging(null);
        if (layoutChanged(saved, next)) store(next);
      },
      onDragCancel: () => setDragging(null),
    },
  };
}
