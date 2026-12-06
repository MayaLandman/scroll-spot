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
```

If you changed an API route or a response model, run `make api-types` and commit the regenerated files: CI fails when the frontend's types don't match the backend.

## Where things go

- Business rules that need no I/O go in `backend/src/scrollspot/domain`. They must not import from the other layers.
- New outside dependencies (a geocoder, a storage engine, an LLM provider) are adapters behind a port in `domain/ports.py`, wired up in `bootstrap.py`.
- Schema changes need an Alembic migration: `cd backend && uv run alembic revision --autogenerate -m "..."`, then review it.
- Interface text goes in `frontend/src/i18n/strings.ts`, in both languages.

## Guidelines

- Keep pull requests small and focused, with a test for new behaviour.
- Tests must not use the network or a real LLM. Use the fakes in `backend/tests/`, local files, or the synthetic clips from `backend/scripts/make_synthetic_eval.py`.
- If a change affects extraction quality, run `make eval` before and after and put the numbers in the pull request.
- Never commit API keys or cookies. `.env` is ignored by git, and the pre-commit hooks check for private keys.
