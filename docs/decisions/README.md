# Architecture decision records

Short notes on the choices that shape the project: the context, what was decided, and what it costs. New decisions get the next number; a reversed decision is marked *Superseded* rather than deleted.

| # | Decision | Status |
|---|---|---|
| [0001](0001-llm-tool-calling.md) | Extract places with an LLM forced to answer through a tool call | Accepted |
| [0002](0002-multi-source-evidence.md) | Combine speech, on-screen text, frames, caption and comments | Accepted |
| [0003](0003-verify-geocoding.md) | Verify every map match instead of trusting it | Accepted |
| [0004](0004-sqlite.md) | SQLite with JSON columns for storage | Superseded by 0007 |
| [0005](0005-pluggable-llm-backends.md) | Pluggable LLM backends behind one interface | Accepted |
| [0006](0006-google-maps-lists.md) | Reach Google Maps lists through links and the user's own browser | Accepted |
| [0007](0007-sqlalchemy-postgres.md) | SQLAlchemy with SQLite for development and Postgres in production | Accepted |
| [0008](0008-job-queue.md) | A job queue port: threads in-process, or Redis workers | Accepted |
| [0009](0009-layered-architecture.md) | Domain, services, adapters and API layers with a composition root, checked by import-linter | Accepted |
| [0010](0010-frontend-stack.md) | React and TypeScript with a client generated from OpenAPI | Accepted |
| [0011](0011-accounts.md) | Sign in with Google for identity only, guests by cookie | Accepted |
| [0012](0012-real-tables.md) | Real tables for what people keep: owners, a column per fact, a table per list | Accepted |
| [0013](0013-untrusted-content.md) | A post is data, and the model that reads it can reach nothing else | Accepted |
| [0014](0014-trip-destinations.md) | Preserve the primary destination and store ordered additional destinations | Proposed |
| [0015](0015-supported-sites.md) | The server opens only the sites it supports, and one post at a time | Proposed |
| [0016](0016-changes-in-one-step.md) | A trip or a list is changed in one step, on the row as it is | Proposed |
