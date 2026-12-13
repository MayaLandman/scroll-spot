import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { I18nProvider } from "../../i18n/I18n";

const italian = {
  id: "I",
  title: "מסעדות איטלקיות",
  icon: "🍝",
  titles: { en: "Italian restaurants" },
};
vi.mock("../../api/google", () => ({
  useInLists: () => (id: string) => (id === "enzo" ? { lists: [italian], unnoted: [] } : null),
}));

const { InListsLine } = await import("./InListsLine");

describe("the lists a place is filed in", () => {
  it("are named on it with their emoji, in the reader's language", () => {
    render(
      <I18nProvider lang="en">
        <InListsLine placeId="enzo" />
      </I18nProvider>,
    );
    expect(screen.getByText("Italian restaurants")).toBeTruthy();
    expect(screen.getByText("🍝")).toBeTruthy();
  });

  it("are nothing for a place in none of them", () => {
    const { container } = render(
      <I18nProvider lang="en">
        <InListsLine placeId="other" />
      </I18nProvider>,
    );
    expect(container.textContent).toBe("");
  });
});
