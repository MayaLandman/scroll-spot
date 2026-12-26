import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";

import { I18nProvider } from "../../i18n/I18n";
import { PlanSection } from "./PlanSection";

it.each([0, "short"] as const)("offers one way to add a place to an empty %s", async (key) => {
  const onAdd = vi.fn();
  render(
    <I18nProvider lang="en">
      <PlanSection
        sectionKey={key}
        title="Section"
        stops={[]}
        empty="No places yet."
        choices={[]}
        onAdd={onAdd}
        onMove={vi.fn()}
        onRemove={vi.fn()}
        onSelect={vi.fn()}
      />
    </I18nProvider>,
  );
  expect(screen.getByText("No places yet.")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Add a place" }));
  expect(onAdd).toHaveBeenCalledOnce();
});
