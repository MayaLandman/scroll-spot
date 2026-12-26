import type { JobSummary } from "../api/client";

/** The latest videos to offer again: each video once, by its newest search (it is searched
 * again for every language and every retry), without the one already open. `jobs` come newest
 * first, as the server lists them. */
export function latestVideos(
  jobs: JobSummary[],
  openId: string | null,
  openUrl: string | undefined,
  limit = 3,
): JobSummary[] {
  const seen = new Set([openUrl]);
  return jobs
    .filter((job) => {
      if (job.id === openId || seen.has(job.url)) return false;
      seen.add(job.url);
      return true;
    })
    .slice(0, limit);
}
