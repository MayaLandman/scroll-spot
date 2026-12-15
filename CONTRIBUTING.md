# Contributing

Thanks for taking a look. Bug reports with a public video link are the most useful thing you can send: they become test cases.

## Setup

You need [uv](https://docs.astral.sh/uv/) and Node 22.

```bash
git clone https://github.com/MayaLandman/scroll-spot.git
cd scroll-spot
make install        # backend and frontend dependencies, pre-commit hooks
make demo           # run everything with sample results
```

For day-to-day work run `make api` and `make web` in two terminals. The Vite dev server proxies `/api` to the backend.

## Before opening a pull request

```bash
make check          # what CI runs: lint, types and tests for both apps
make test-pg        # the backend tests on Postgres 18 (needs Docker), as CI also runs them
```

If you changed an API route or a response model, run `make api-types` and commit the regenerated files: CI fails when the frontend's types don't match the backend.

## Where things go

- Business rules that need no I/O go in `backend/src/scrollspot/domain`. They must not import from the other layers.
- Layers import only the ones below them: entry points > `api` > `bootstrap` > `services` | `adapters` > `domain` | `core`. Services and adapters never import each other; they meet in the ports of `domain/ports.py`. `make lint` checks this with import-linter ([decision 0009](docs/decisions/0009-layered-architecture.md)).
- New outside dependencies (a geocoder, a storage engine, an LLM provider) are adapters behind a port in `domain/ports.py`, wired up in `bootstrap.py`.
- Schema changes need an Alembic migration: `cd backend && uv run alembic revision --autogenerate -m "..."`, then review it. A fact is a column and a list is a table of its own ([decision 0012](docs/decisions/0012-real-tables.md)); constraints are named by the naming convention in `adapters/db/tables.py`; a migration that moves data reads it as stored, not through the models. Run `make test-pg` too: CI runs every test on Postgres. `make lint` checks the SQL a new migration runs on Postgres with Squawk: a lock or statement timeout, no index built without `CONCURRENTLY` on a table in use, no table dropped unless the migration says why (`-- squawk-ignore ban-drop-table`).
- Interface text goes in `frontend/src/i18n/he.ts` and `en.ts`; TypeScript fails the build when a key is missing in one, and the lint rule `scrollspot/no-literal-text` fails on text written straight into a component. Saved data (names, cities, addresses, why) is read through `lib/localize.ts`, which uses the translations the server keeps.
- Categories are one list, `backend/src/scrollspot/domain/categories.py`. Adding one there adds it to the API types, and TypeScript then asks for its name, plural, emoji and colour.

## Guidelines

- Keep pull requests small and focused, with a test for new behaviour.
- Tests must not use the network or a real LLM. Use the fakes in `backend/tests/`, local files, or the synthetic clips from `backend/scripts/make_synthetic_eval.py`.
- If a change affects extraction quality, run `make eval` before and after and put the numbers in the pull request.
- Never commit API keys or cookies. `.env` is ignored by git, and the pre-commit hooks check for private keys.
