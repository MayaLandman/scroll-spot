import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { I18nProvider } from "../../i18n/I18n";
import { Mentions } from "./Mentions";

const mention = (video: string, author: string, why: string, language: string) => ({
  video,
  author,
  why,
  quote: null,
  at: 12,
  language,
  added_at: 1,
});

describe("Mentions", () => {
  const mentions = [
    mention("https://www.tiktok.com/@a/video/1", "a", "The best carbonara.", "en"),
    mention("https://www.tiktok.com/@b/video/2", "b", "הקרבונרה הכי טובה.", "he"),
    mention("https://www.tiktok.com/@c/video/3", "c", "Shown already.", "en"),
  ];

  it("counts every video and lists the others, in the reader's language only", async () => {
    render(
      <I18nProvider lang="en">
        <Mentions mentions={mentions} shown="https://www.tiktok.com/@c/video/3" />
      </I18nProvider>,
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "Recommended in 3 videos" }));
    expect(screen.getByText("The best carbonara.")).toBeTruthy();
    expect(screen.queryByText("הקרבונרה הכי טובה.")).toBeNull();
    expect(screen.queryByText("Shown already.")).toBeNull();
    expect(screen.getByText("@b · 0:12")).toBeTruthy();
  });

  it("says nothing when the only video is the one the card plays", () => {
    const { container } = render(
      <I18nProvider lang="en">
        <Mentions mentions={mentions.slice(2)} shown="https://www.tiktok.com/@c/video/3" />
      </I18nProvider>,
    );
    expect(container.textContent).toBe("");
  });
});
