import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { I18nProvider } from "../../i18n/I18n";
import { savedPlace } from "../../test/savedPlace";
import { LibraryPhoto } from "./LibraryPhoto";

const api = vi.hoisted(() => ({ details: vi.fn(), about: vi.fn() }));
vi.mock("../../api/places", () => ({ usePlaceDetails: api.details, usePlaceAbout: api.about }));
function show(lon: number) {
  const onOpen = vi.fn();
  const { container } = render(
    <I18nProvider lang="en">
      <LibraryPhoto
        place={savedPlace({ id: "Terrazza del Pincio", lat: 41.9113, lon })}
        onOpen={onOpen}
      />
    </I18nProvider>,
  );
  return { img: container.querySelector("img"), onOpen };
}
it("pairs a local photo with its source and license, and hides broken images", () => {
  api.details.mockReturnValue({});
  api.about.mockReturnValue({});
  const { img, onOpen } = show(12.4787);
  expect(img).toHaveAttribute("src", "/places/pincio.jpg");
  expect(api.details).toHaveBeenCalledWith({ savedId: "Terrazza del Pincio" }, "en", false);
  expect(api.about).toHaveBeenLastCalledWith(undefined, "en");
  fireEvent.load(img!);
  expect(screen.getByRole("link", { name: /Sonse/ })).toHaveAttribute(
    "href",
    expect.stringContaining("commons.wikimedia.org"),
  );
  expect(screen.getByRole("link", { name: "CC BY 2.0" })).toBeVisible();
  fireEvent.click(img!);
  expect(onOpen).toHaveBeenCalledOnce();
  fireEvent.error(img!);
  expect(img).not.toBeInTheDocument();
  expect(screen.queryByText(/Sonse/)).toBeNull();
});
it("never borrows the photo of a namesake in a different location", () => {
  api.details.mockReturnValue({});
  api.about.mockReturnValue({});
  expect(show(14).img).toBeNull();
  expect(api.about).toHaveBeenLastCalledWith(expect.objectContaining({ lon: 14 }), "en");
});
it("reuses an opened provider photo with its credit", () => {
  api.details.mockReturnValue({
    data: {
      source: "google",
      photo: { url: "/provider.jpg", credit: "Photographer", credit_url: null },
    },
  });
  api.about.mockReturnValue({});
  const { img } = show(14);
  expect(img).toHaveAttribute("src", "/provider.jpg");
  fireEvent.load(img!);
  expect(screen.getByText(/Photographer/)).toBeVisible();
  expect(api.about).toHaveBeenLastCalledWith(undefined, "en");
});
