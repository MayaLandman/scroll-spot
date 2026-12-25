import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";

import { Sheet } from "./Sheet";

function Example() {
  const [open, setOpen] = useState(false);
  const [nested, setNested] = useState(false);
  return (
    <>
      <button onClick={() => setOpen(true)}>Open</button>
      <button>Behind</button>
      <Sheet open={open} onClose={() => setOpen(false)} title="Places" closeLabel="Close places">
        <input aria-label="Name" />
        <button onClick={() => setNested(true)}>Video</button>
        <button disabled>Unavailable</button>
      </Sheet>
      <Sheet open={nested} onClose={() => setNested(false)} title="Video" closeLabel="Close video">
        <button>Play</button>
      </Sheet>
    </>
  );
}

describe("sheet keyboard navigation", () => {
  it("keeps Tab and Shift+Tab in the sheet and restores the opener on Escape", async () => {
    const user = userEvent.setup();
    render(<Example />);
    await user.click(screen.getByRole("button", { name: "Open" }));
    expect(screen.getByRole("dialog")).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("button", { name: "Close places" })).toHaveFocus();
    await user.tab({ shift: true });
    expect(screen.getByRole("button", { name: "Video" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("button", { name: "Close places" })).toHaveFocus();
    screen.getByRole("button", { name: "Behind" }).focus();
    expect(screen.getByRole("dialog")).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open" })).toHaveFocus();
    expect(document.body.style.overflow).toBe("");
  });

  it("closes only the top sheet and keeps scrolling locked until both close", async () => {
    const user = userEvent.setup();
    render(<Example />);
    await user.click(screen.getByRole("button", { name: "Open" }));
    await user.click(screen.getByRole("button", { name: "Video" }));
    expect(screen.getAllByRole("dialog")).toHaveLength(2);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.getByRole("dialog", { name: "Places" })).toBeInTheDocument();
    expect(screen.queryByRole("dialog", { name: "Video" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Video" })).toHaveFocus();
    expect(document.body.style.overflow).toBe("hidden");
    await user.keyboard("{Escape}");
    expect(document.body.style.overflow).toBe("");
  });
});
