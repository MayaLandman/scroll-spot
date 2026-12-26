import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { MapPoint } from "../lib/cards";

const point = { id: "a", name: "Giolitti", lat: 41.9, lon: 12.48 } as MapPoint;

/** LazyMap as a new visit has it, with the map's code answering as given. */
async function visit(code: () => object) {
  vi.resetModules();
  vi.doMock("./MapView", code);
  return (await import("./LazyMap")).MapView;
}

describe("the map, fetched when a screen shows one", () => {
  afterEach(() => vi.doUnmock("./MapView"));

  it("holds the map's place until it is there", async () => {
    const MapView = await visit(() => ({ MapView: () => <p>the map</p> }));
    const { container } = render(<MapView points={[point]} className="sm:h-96" />);
    expect(container.firstElementChild).toHaveClass("h-[30rem]", "sm:h-96");
    expect(await screen.findByText("the map")).toBeVisible();
  });

  it("leaves the rest of the page when it can't be fetched, and asks again next time", async () => {
    let online = false;
    const MapView = await visit(() => {
      if (!online) throw new Error("Failed to fetch dynamically imported module");
      return { MapView: () => <p>the map</p> };
    });
    const { container, unmount } = render(
      <>
        <p>the places</p>
        <MapView points={[point]} />
      </>,
    );
    await expect(import("./MapView")).rejects.toThrow();
    await act(async () => new Promise((done) => setTimeout(done, 50)));
    expect(screen.getByText("the places")).toBeVisible();
    expect(container.querySelector(".bg-fill")).toBeInTheDocument();

    unmount();
    online = true;
    render(<MapView points={[point]} />);
    expect(await screen.findByText("the map")).toBeVisible();
  });
});
