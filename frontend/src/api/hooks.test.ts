import { QueryClient, QueryObserver } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { SavedPlace } from "./client";
import { forgetAccount, keys, withSaved } from "./hooks";

const place = (id: string, name = id) => ({ id, name }) as SavedPlace;

describe("saved places the server answered with", () => {
  it("join the lists at once, newest first, replacing the same place", () => {
    const list = [place("a"), place("b", "Old name")];
    expect(withSaved(list, [place("c"), place("b", "New name")]).map((p) => p.name)).toEqual([
      "c",
      "New name",
      "a",
    ]);
    // Before the lists were ever fetched.
    expect(withSaved(undefined, [place("c")])).toHaveLength(1);
  });
});

describe("signing out", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("leaves nothing of the account on the device", async () => {
    const remove = vi.fn(async () => true);
    vi.stubGlobal("caches", { delete: remove });
    const client = new QueryClient();
    client.setQueryData(["trips"], ["Rome"]);
    client.setQueryData(["me"], { user: null });
    // The saved places are on screen, and the server can't be reached to replace them.
    const shown = new QueryObserver(client, {
      queryKey: keys.places,
      queryFn: () => Promise.reject(new Error("offline")),
      initialData: undefined as SavedPlace[] | undefined,
      staleTime: Infinity,
      retry: false,
    });
    client.setQueryData(keys.places, [place("a")]);
    const stop = shown.subscribe(() => undefined);

    await forgetAccount(client);
    expect(remove).toHaveBeenCalledWith("places");
    expect(client.getQueryData(keys.places)).toBeUndefined();
    expect(client.getQueryData(["trips"])).toBeUndefined();
    // The page itself stays: who is signed in is only asked again.
    expect(client.getQueryData(["me"])).toBeDefined();
    stop();
  });
});
