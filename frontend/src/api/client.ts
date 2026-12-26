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
export type NewPlace = Schemas["NewPlace"];
/** A place a map search found, ready to save. */
export type FoundPlace = Schemas["FoundPlace"];
export type PlaceDetails = Schemas["PlaceDetails"];
export type OpeningHours = Schemas["OpeningHours"];
export type Localized = Schemas["Localized-Output"];
/** A kind of place to explore around a trip. */
export type Kind = paths["/api/places/nearby"]["get"]["parameters"]["query"]["kind"];
export type Route = Schemas["Route"];
export type ExtractionResult = Schemas["ExtractionResult"];

export class ApiError extends Error {
  /** The HTTP status, to tell what is missing (404) from what failed. */
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

/** openapi-fetch returns `{ data, error }`; turn errors into exceptions for React Query. */
export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.error !== undefined || result.data === undefined) {
    const detail = (result.error as { detail?: unknown } | undefined)?.detail;
    const message = typeof detail === "string" ? detail : `HTTP ${result.response.status}`;
    throw new ApiError(message, result.response.status);
  }
  return result.data;
}
