import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";

import { I18nProvider } from "../../i18n/I18n";
import { savedPlace } from "../../test/savedPlace";
import { LinkForm } from "./LinkForm";
import { Welcome } from "./Welcome";

vi.mock("../../api/hooks", () => ({
  usePlaces: () => ({ data: [savedPlace({ id: "a", city: "Rome", country_code: "IT" })] }),
}));

describe("the new start page", () => {
  it("still submits the actual pasted URL and links the saved city to its collection", async () => {
    const submit = vi.fn();
    render(
      <MemoryRouter>
        <I18nProvider lang="en">
          <Welcome onSubmit={submit} busy={false} />
        </I18nProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { level: 1, name: "ScrollSpot" })).toHaveTextContent(
      "ScrollSpot",
    );
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox"), "https://youtu.be/example");
    await user.click(screen.getByRole("button", { name: "Find the places" }));
    expect(submit).toHaveBeenCalledWith(["https://youtu.be/example"]);
    expect(screen.getByRole("link", { name: /Rome/ })).toHaveAttribute(
      "href",
      "/lists?city=IT%7Crome",
    );
  });

  it("searches saved places on Enter without submitting a video, and can clear the query", async () => {
    const user = userEvent.setup();
    const submit = vi.fn();
    const search = vi.fn();
    render(
      <I18nProvider lang="he">
        <LinkForm onSubmit={submit} onSearch={search} />
      </I18nProvider>,
    );
    const field = screen.getByRole("textbox");
    expect(field).toHaveAttribute("dir", "rtl");
    await user.type(field, "רומא{Enter}");
    expect(search).toHaveBeenCalledWith("רומא");
    expect(submit).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "ניקוי החיפוש" }));
    expect(field).toHaveValue("");
    expect(field).toHaveFocus();
    await user.type(field, "https://youtu.be/example");
    expect(field).toHaveAttribute("dir", "ltr");
  });
});
