import createClient from "openapi-fetch";

import type { components, paths } from "./schema";

/** Typed client generated from the backend's OpenAPI schema (`make api-types`). */
export const api = createClient<paths>({ baseUrl: import.meta.env.VITE_API_URL ?? "" });

type Schemas = components["schemas"];
export type Job = Schemas["Job"];
export type JobSummary = Schemas["JobSummary"];
export type JobStatus = Schemas["JobStatus"];
export type ResolvedPlace = Schemas["ResolvedPlace"];
export type SavedPlace = Schemas["SavedPlace"];
export type NewPlace = Schemas["NewPlace-Input"];
/** A place a map search found, ready to save. */
export type FoundPlace = Schemas["NewPlace-Output"];
export type ExtractionResult = Schemas["ExtractionResult"];

export class ApiError extends Error {}

/** openapi-fetch returns `{ data, error }`; turn errors into exceptions for React Query. */
export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.error !== undefined || result.data === undefined) {
    const detail = (result.error as { detail?: unknown } | undefined)?.detail;
    const message = typeof detail === "string" ? detail : `HTTP ${result.response.status}`;
    throw new ApiError(message);
  }
  return result.data;
}
