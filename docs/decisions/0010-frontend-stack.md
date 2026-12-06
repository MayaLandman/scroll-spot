# 0010. React and TypeScript with a client generated from OpenAPI

**Status:** Accepted

## Context
The first web app was one HTML file with inline JavaScript. It worked, but every new screen made it harder to change safely, nothing checked that it matched the API, and it could not be installed or receive shared links.

## Decision
- **React 19 + TypeScript + Vite**, organized by feature, with **TanStack Query** for server state (polling, caching, optimistic updates) and **React Router**.
- **Tailwind CSS 4** with design tokens as CSS variables, so light and dark mode come from one palette.
- **A typed client generated from the backend's OpenAPI schema** (`openapi-typescript` + `openapi-fetch`). Response models mark always-present fields as required, so the types need no defensive defaults. CI regenerates the types and fails if they changed.
- **PWA** with a Web Share Target, so the app appears in Android's share sheet.
- **MapLibre GL** with free vector tiles, so maps need no API key.

## Consequences
- A field renamed in the backend breaks the frontend build, not production.
- The built app is served by the API from the same origin, so there is no CORS in production and one image to deploy.
- A Node build step joins the toolchain; the multi-stage Dockerfile keeps it out of the runtime image.
