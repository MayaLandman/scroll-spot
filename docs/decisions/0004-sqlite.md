# 0004. SQLite with JSON columns for storage

**Status:** Accepted, to be revisited before multi-user launch

## Context
The service needs to keep jobs, saved places and a result cache. It runs as one process, on a laptop or a small container, and the data models are still changing.

## Decision
Use SQLite in WAL mode through one shared connection guarded by a lock. Rows store the Pydantic models as JSON, with only the columns needed for lookups and ordering broken out.

## Consequences
- Zero setup: no database server, the whole state is one file, easy to back up and to mount as a Docker volume.
- Model changes need no migrations. Old rows are validated by the current model on read.
- One writer at a time and one machine. A multi-user deployment will need Postgres and a separate job queue. The storage classes (`JobStore`, `PlaceStore`, `ResultCache`) are the only code that would change.
