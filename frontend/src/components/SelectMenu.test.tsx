import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SelectMenu } from "./SelectMenu";

const options = ["Barcelona", "Rome", "Salou", "Tel Aviv"].map((label) => ({
  value: label.toLowerCase(),
  label,
}));

function show(initial = "rome") {
  const picked = vi.fn();
  function Field() {
    const [value, setValue] = useState(initial);
    return (
      <SelectMenu
        label="City"
        options={options}
        value={value}
        onChange={(next) => {
          picked(next);
          setValue(next);
        }}
        buttonClassName=""
      />
    );
  }
  render(
    <>
      <Field />
      <button type="button">Elsewhere</button>
    </>,
  );
  return { picked, user: userEvent.setup(), field: screen.getByRole("combobox", { name: "City" }) };
}

/** The option the keyboard is on. */
const current = (field: HTMLElement) =>
  document.getElementById(field.getAttribute("aria-activedescendant") ?? "");

afterEach(() => void vi.restoreAllMocks());

describe("SelectMenu", () => {
  it("opens on the current choice and picks another with a click", async () => {
    const { picked, user, field } = show();
    await user.click(field);
    expect(screen.getByRole("option", { selected: true })).toHaveTextContent("Rome");
    expect(field).toHaveFocus();
    await user.click(screen.getByRole("option", { name: "Salou" }));
    expect(picked).toHaveBeenCalledExactlyOnceWith("salou");
    expect(field).toHaveTextContent("Salou");
    expect(field).toHaveFocus();
    expect(screen.queryByRole("listbox")).toBeNull();
  });

  it("closes without choosing on a second click, Escape, Tab or a click elsewhere", async () => {
    const { picked, user, field } = show();
    const ways = [
      () => user.click(field),
      () => user.keyboard("{ArrowDown}{Escape}"),
      () => user.tab(),
      () => user.click(screen.getByRole("button", { name: "Elsewhere" })),
    ];
    for (const leave of ways) {
      await user.click(field);
      expect(screen.getByRole("listbox")).toBeInTheDocument();
      await leave();
      expect(screen.queryByRole("listbox")).toBeNull();
    }
    expect(picked).not.toHaveBeenCalled();
  });

  it("is worked from the keyboard, staying within the list", async () => {
    const { picked, user, field } = show();
    await user.tab();
    await user.keyboard("{Enter}{End}{ArrowDown}");
    expect(current(field)).toHaveTextContent("Tel Aviv");
    await user.keyboard("{Home}{ArrowUp}");
    expect(current(field)).toHaveTextContent("Barcelona");
    await user.keyboard("{Enter}");
    expect(picked).toHaveBeenCalledExactlyOnceWith("barcelona");
  });

  it("finds a choice by typing its name, spaces included", async () => {
    const { picked, user, field } = show();
    await user.tab();
    await user.keyboard("tel a");
    expect(current(field)).toHaveTextContent("Tel Aviv");
    await user.keyboard("{Enter}");
    expect(picked).toHaveBeenCalledExactlyOnceWith("tel aviv");
  });

  it("shows the first choice when its value is no longer offered", async () => {
    const { picked, user, field } = show("paris");
    expect(field).toHaveTextContent("Barcelona");
    await user.click(field);
    await user.click(screen.getByRole("option", { name: "Barcelona" }));
    expect(picked).toHaveBeenCalledExactlyOnceWith("barcelona");
  });

  it.each([
    { where: "with room to the left", right: 340, start: "0px" },
    { where: "near the screen's edge", right: 132, start: "-80px" },
  ])("opens to the left in Hebrew, $where", async ({ right, start }) => {
    const { field } = show();
    field.style.direction = "rtl";
    vi.spyOn(field, "getBoundingClientRect").mockReturnValue({ right } as DOMRect);
    vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(200);
    fireEvent.click(field);
    expect(document.querySelector<HTMLElement>("[role=listbox]")?.style.insetInlineStart).toBe(
      start,
    );
  });
});
