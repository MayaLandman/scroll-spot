import { QueryClient, QueryClientProvider, QueryObserver } from "@tanstack/react-query";
import { renderHook } from "@testing-library/react";
import { createElement, type ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { api, type SavedPlace } from "./client";
import { forgetAccount, keys, useSignOut, withSaved } from "./hooks";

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
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  /** An account's data in the app, with its places on screen and no server to replace them. */
  function signedIn() {
    const client = new QueryClient();
    client.setQueryData(["trips"], ["Rome"]);
    client.setQueryData(["me"], { user: null });
    client.setQueryData(keys.places, [place("a")]);
    const shown = new QueryObserver(client, {
      queryKey: keys.places,
      queryFn: () => Promise.reject(new Error("offline")),
      staleTime: Infinity,
      retry: false,
    });
    shown.subscribe(() => undefined);
    return client;
  }

  it("leaves nothing of the account on the device", async () => {
    const remove = vi.fn(async () => true);
    vi.stubGlobal("caches", { delete: remove });
    const client = signedIn();

    await forgetAccount(client);
    expect(remove).toHaveBeenCalledWith("places");
    expect(client.getQueryData(keys.places)).toBeUndefined();
    expect(client.getQueryData(["trips"])).toBeUndefined();
    // The page itself stays: who is signed in is only asked again.
    expect(client.getQueryData(["me"])).toBeDefined();
  });

  it("clears the screen when the browser refuses its storage", async () => {
    vi.stubGlobal("caches", { delete: () => Promise.reject(new Error("SecurityError")) });
    const client = signedIn();
    await forgetAccount(client);
    expect(client.getQueryData(keys.places)).toBeUndefined();
  });

  it("keeps everything when the server refused", async () => {
    vi.spyOn(api, "POST").mockResolvedValue({
      response: new Response(null, { status: 500 }),
    } as never);
    const client = signedIn();
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(QueryClientProvider, { client }, children);
    const { result } = renderHook(() => useSignOut(), { wrapper });
    await expect(result.current.mutateAsync()).rejects.toThrow("HTTP 500");
    expect(client.getQueryData(keys.places)).toHaveLength(1);
  });
});
