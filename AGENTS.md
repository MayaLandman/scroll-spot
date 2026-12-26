# ScrollSpot

Turns TikTok, Instagram and YouTube recommendation videos into verified places on a map, and puts them into the user's own Google Maps lists. Python and FastAPI backend (`backend/`, uv), React and TypeScript PWA (`frontend/`, Vite).

Instructions for any AI agent working here. Claude Code reads them through `CLAUDE.md`, Codex reads this file directly: edit them here only.

## Working rules

- Build only what was asked. No extra features, options, buttons or explanations on screen. If something seems missing, suggest it instead of adding it.
- Some features were removed on purpose. Check the "Removed" sections of `CHANGELOG.md` before bringing one back.
- Clean, efficient code, split into small files by responsibility. Reuse what exists (`frontend/src/components`, `frontend/src/lib`, `backend/src/scrollspot/domain`) before writing something new, and delete code a change leaves unused.
- Free infrastructure only for now. Paid keys (Google Places, the Claude API) stay optional, with a free fallback.
- New behaviour comes with a test.

## Commands

Run from the repository root. `make help` lists the rest.

| | |
|---|---|
| `make install` | Dependencies of both apps, and the git hooks |
| `make demo` | The whole app with sample results on :8000, no keys |
| `make api` and `make web` | Development: API on :8000, web app on :5173 |
| `make check` | Lint, types and tests. Must pass before a change is done |
| `make test-pg` | Backend tests on Postgres 18 (needs Docker). Run after a database change |
| `make api-types` | Regenerate the frontend's API types. Run after changing a route or a response model |

One backend test: `cd backend && uv run pytest tests/test_trips.py -k name`
One frontend test: `cd frontend && npx vitest run src/lib/search.test.ts`

## Backend

- Layers import only downwards: `cli` / `worker` > `api` > `bootstrap` > `services` | `adapters` > `domain` | `core`. Services and adapters never import each other. `make lint` enforces it.
- A new outside service is an adapter behind a port in `domain/ports.py`, wired up in `bootstrap.py`.
- Everything a person keeps belongs to an owner. Every query for it takes the owner.
- A schema change needs a new Alembic migration in `adapters/db/migrations/versions`, never an edit to an existing one. It must work on both SQLite and Postgres.
- Tests use no network and no real LLM: use the fakes in `backend/tests`. Coverage stays at 85% or more.

## Frontend

- Hebrew first, right to left, with English beside it. Every text goes in both `src/i18n/he.ts` and `src/i18n/en.ts`, never in a component.
- Hebrew quotation marks are ״…״.
- Use logical classes (`ms-`, `pe-`, `text-start`), not left and right ones, so both directions work.
- Lists of names are alphabetical in the reader's language, with `byName` from `src/lib/alphabet.ts`.
- Colours come from the tokens in `src/styles/index.css`, not from hex values in components. The trip cover drawings (`features/trips/covers/art.tsx`) are the exception.
- Keep screens uncluttered: long sections fold, and details wait until they are needed.
- The user's own Google Maps lists decide how places are divided. Never ask people to organise again what they already organised there.

## Finishing a change

- Add a line under "Unreleased" in `CHANGELOG.md`.
- Record an architectural decision as the next number in `docs/decisions/`.
- The commit title says what is now true for the user or the code: "A saved place is found on the map in its own name's language".
- Never commit keys, cookies or `.env`.

More detail: `CONTRIBUTING.md`, `docs/architecture.md`.
