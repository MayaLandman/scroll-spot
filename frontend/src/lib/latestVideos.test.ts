import { expect, it } from "vitest";

import type { JobSummary } from "../api/client";
import { latestVideos } from "./latestVideos";

const job = (id: string, video: string) => ({ id, url: `https://youtu.be/${video}` }) as JobSummary;

it("offers each video once, by its newest search", () => {
  const jobs = [job("5", "a"), job("4", "b"), job("3", "a"), job("2", "c"), job("1", "d")];
  expect(latestVideos(jobs, null, undefined).map((j) => j.id)).toEqual(["5", "4", "2"]);
});

it("leaves out the video that is open, whichever of its searches it is", () => {
  const jobs = [job("3", "a"), job("2", "a"), job("1", "b")];
  expect(latestVideos(jobs, "2", "https://youtu.be/a").map((j) => j.id)).toEqual(["1"]);
  // Before the open search has loaded, only its id is known.
  expect(latestVideos(jobs, "3", undefined).map((j) => j.id)).toEqual(["2", "1"]);
});
