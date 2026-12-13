import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { I18nProvider } from "../../i18n/I18n";

const cafes = { id: "C", title: "Cafés", titles: {} };
vi.mock("../../api/google", () => ({
  useInLists: () => (id: string) =>
    ({
      quiet: { lists: [cafes], unnoted: [cafes] },
      noted: { lists: [cafes], unnoted: [] },
    })[id] ?? null,
}));

const { NoteMark } = await import("./NoteMark");

const show = (placeId: string) =>
  render(
    <I18nProvider lang="en">
      <NoteMark placeId={placeId} />
      <p>elsewhere</p>
    </I18nProvider>,
  );

describe("the mark of a place with no note in Google Maps", () => {
  it("is a quiet dot that says so on a tap, and closes on Escape or a tap elsewhere", async () => {
    const user = userEvent.setup();
    show("quiet");
    const mark = screen.getByRole("button", { name: "The note in Google Maps" });
    const said = () => screen.getByRole("status").textContent;
    expect(said()).toBe("");
    await user.click(mark);
    expect(said()).toBe("No note on this place in the list “Cafés” in Google Maps");
    await user.keyboard("{Escape}");
    expect(said()).toBe("");
    await user.click(mark);
    await user.click(screen.getByText("elsewhere"));
    expect(said()).toBe("");
  });

  it("shows on the mouse over it", async () => {
    const user = userEvent.setup();
    show("quiet");
    await user.hover(screen.getByRole("button", { name: "The note in Google Maps" }));
    expect(screen.getByRole("status").textContent).toMatch(/No note/);
  });

  it("is not there where the list has a note, or the place is in no linked list", () => {
    show("noted");
    show("elsewhere");
    expect(screen.queryByRole("button", { name: "The note in Google Maps" })).toBeNull();
  });
});
