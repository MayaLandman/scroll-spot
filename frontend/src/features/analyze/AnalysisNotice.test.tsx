import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { I18nProvider } from "../../i18n/I18n";
import { AnalysisNotice } from "./AnalysisNotice";

describe("partial analysis", () => {
  it("explains a partial result without exposing internal error details", () => {
    render(
      <I18nProvider>
        <AnalysisNotice warnings={["OCR failed: /private/server/path"]} complete />
      </I18nProvider>,
    );
    expect(screen.getByRole("status")).toBeInTheDocument();
    expect(screen.queryByText(/private\/server/)).not.toBeInTheDocument();
  });

  it("does not label a successful or still-running analysis as partial", () => {
    const { rerender } = render(
      <I18nProvider><AnalysisNotice warnings={[]} complete /></I18nProvider>,
    );
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    rerender(
      <I18nProvider><AnalysisNotice warnings={["OCR failed"]} complete={false} /></I18nProvider>,
    );
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });
});
