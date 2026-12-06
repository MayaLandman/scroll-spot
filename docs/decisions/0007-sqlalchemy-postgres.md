# 0007. SQLAlchemy with SQLite for development and Postgres in production

**Status:** Accepted. Supersedes [0004](0004-sqlite.md).

## Context
Going public means many users, several API processes and separate workers writing at the same time. SQLite allows one writer and one machine. At the same time, a zero-setup local run is what makes the project easy to try, test and develop.

## Decision
Use SQLAlchemy 2 (typed ORM) for all storage, with Alembic migrations applied on startup. The database is a URL: SQLite in the data directory by default, Postgres with `SCROLLSPOT_DATABASE_URL`. JSON columns use `JSONB` on Postgres. Every user-facing table has an `owner` column from the start.

## Consequences
- The same repositories run on both engines. CI runs the storage tests on real Postgres.
- Schema changes are reviewed migrations, not ad-hoc `CREATE TABLE IF NOT EXISTS`.
- The first migration carries over data from the hand-written 0.2 schema, so nobody loses saved lists.
- Adding accounts needs no data migration: rows already belong to an owner.
