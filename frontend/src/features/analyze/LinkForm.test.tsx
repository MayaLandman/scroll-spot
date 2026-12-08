import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { I18nProvider } from "../../i18n/I18n";
import { LinkForm } from "./LinkForm";

function setup() {
  const onSubmit = vi.fn();
  render(
    <I18nProvider lang="en">
      <LinkForm onSubmit={onSubmit} />
    </I18nProvider>,
  );
  return { onSubmit, user: userEvent.setup(), field: screen.getByLabelText("Paste a video link") };
}

describe("LinkForm", () => {
  it("submits the links found in pasted share text", async () => {
    const { onSubmit, user, field } = setup();
    await user.type(field, "Look https://vt.tiktok.com/ZS1/");
    await user.click(screen.getByRole("button", { name: "Find the places" }));
    expect(onSubmit).toHaveBeenCalledWith(["https://vt.tiktok.com/ZS1/"]);
  });

  it("explains what to do when there is no link", async () => {
    const { onSubmit, user, field } = setup();
    await user.type(field, "rome food");
    await user.click(screen.getByRole("button", { name: "Find the places" }));
    expect(onSubmit).not.toHaveBeenCalled();
    expect(screen.getByText(/No link found/)).toBeInTheDocument();
  });

  it("offers a batch search for several links", async () => {
    const { user, field } = setup();
    await user.type(field, "https://youtu.be/a{Shift>}{Enter}{/Shift}https://youtu.be/b");
    expect(screen.getByRole("button", { name: "Find the places in 2 videos" })).toBeInTheDocument();
  });
});
