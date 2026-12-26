import { render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";

import type { JobSummary } from "../../api/client";
import { I18nProvider } from "../../i18n/I18n";
import { RecentJobs } from "./RecentJobs";

it("sets a Latin platform name apart from the Hebrew count after it", () => {
  const job = {
    id: "1",
    url: "https://www.tiktok.com/@a/video/1",
    status: "done",
    places: 7,
    summary: "7 places in Rome",
    language: "en",
    translations: {},
    created_at: new Date().toISOString(),
  } as unknown as JobSummary;
  render(
    <I18nProvider lang="he">
      <RecentJobs jobs={[job]} onOpen={vi.fn()} />
    </I18nProvider>,
  );
  expect(screen.getByText("TikTok").tagName).toBe("BDI");
  expect(screen.getByRole("button")).toHaveTextContent("TikTok · 7 מקומות · עכשיו");
  expect(screen.getByText("7 places in Rome")).toHaveAttribute("dir", "auto");
});
