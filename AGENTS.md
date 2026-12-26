# ScrollSpot

ScrollSpot extracts recommended places from TikTok, Instagram and YouTube videos, verifies them on a map, and adds them to the user's own Google Maps lists.

- `backend/`: Python and FastAPI service, managed with uv.
- `frontend/`: React and TypeScript PWA, built with Vite.

This file is the single source of instructions for AI coding agents. Codex reads it directly, and Claude Code imports it through `CLAUDE.md`.

## Working agreement

- Read `docs/features.md` before starting, to know what the app already does.
- Implement only the requested scope. Do not add features, options, controls or on-screen explanations that were not requested.
- At the end of each task, propose one improvement to the product, with a preference for advanced uses of AI. Do not implement it without explicit approval.
- Some features were removed intentionally. Review the "Removed" sections of `CHANGELOG.md` before reintroducing one.
- Keep code clean and efficient, in small files with a single responsibility. Reuse existing modules (`frontend/src/components`, `frontend/src/lib`, `backend/src/scrollspot/domain`) before adding new ones, and delete code that a change makes obsolete.
- Use free infrastructure only at this stage. Paid keys (Google Places, the Claude API) remain optional and require a free fallback.
- Cover new behaviour with tests.

## Pull requests

- Make every change on its own branch and open a pull request into `main`. Never push to `main` directly.
- Describe what changed, why, and how it was tested.
- Request a review from the other agent, in a comment on the pull request: Claude Code writes `@codex review`, and Codex writes `@claude review`.
- Reply to every finding and suggestion on the pull request: fix it, or explain why it does not apply.
- After pushing fixes, request the review again in a new comment, and repeat until the latest commit has a review with nothing left open. If the agents still disagree, leave the decision to the repository owner.
- Merge only with explicit approval.

## Code Review Rules

These rules apply to every review, by either agent.

- **Review strictly.** Read the whole diff and the code that depends on it. Look for incorrect behaviour, missed edge cases, security and privacy risks, lost data, broken project rules, and tests that would still pass without the change. Do not take the description's claims as proof.
- **Suggest improvements.** Point out simpler code, duplication, reuse of an existing module, and unnecessary cost: queries, network requests, model calls, or bundle size. Treat a concrete improvement of this kind as P1 so that it is reported, and start it with "Suggestion:".
- **Make each comment actionable.** Place it on the relevant line, and state the problem, when it happens or what it costs, and a proposed fix.
- Leave formatting and lint to CI, and stay within the scope of the pull request. Do not invent findings: when there are none, say what was checked.

## Commands

Run from the repository root. `make help` lists all targets.

| Command | Purpose |
|---|---|
| `make install` | Install the dependencies of both apps and the git hooks |
| `make demo` | Run the full app with sample results on :8000, without API keys |
| `make api`, `make web` | Run the API on :8000 and the web app on :5173 for development |
| `make check` | Run lint, type checks and tests. Required before a change is complete |
| `make test-pg` | Run the backend tests on Postgres 18 (requires Docker). Required after a database change |
| `make api-types` | Regenerate the frontend API types. Required after changing a route or a response model |

Single backend test: `cd backend && uv run pytest tests/test_trips.py -k name`
Single frontend test: `cd frontend && npx vitest run src/lib/search.test.ts`

## Backend conventions

- Dependencies point downwards only: `cli` / `worker` > `api` > `bootstrap` > `services` | `adapters` > `domain` | `core`. Services and adapters never import each other. `make lint` enforces this.
- Implement each external service as an adapter behind a port in `domain/ports.py`, and wire it in `bootstrap.py`.
- All user data belongs to an owner. Scope every query to that owner.
- Every schema change requires a new Alembic migration in `adapters/db/migrations/versions`. Never modify an existing migration. Migrations must support both SQLite and Postgres.
- Tests must not access the network or a real LLM. Use the fakes in `backend/tests`. Coverage must remain at 85% or higher.

## Frontend conventions

- Hebrew (RTL) is the primary language and English is fully supported. Define all interface text in both `src/i18n/he.ts` and `src/i18n/en.ts`, never inside a component.
- Use Hebrew quotation marks (״…״) in Hebrew text.
- Use logical CSS classes (`ms-`, `pe-`, `text-start`) instead of physical left and right classes.
- Sort lists of names alphabetically in the active language, using `byName` from `src/lib/alphabet.ts`.
- Use the colour tokens in `src/styles/index.css` instead of hex values in components. The trip cover illustrations (`features/trips/covers/art.tsx`) are the exception.
- Keep screens uncluttered: collapse long sections and reveal details on demand.
- The user's own Google Maps lists define how places are grouped. Never require users to reorganise what they have already organised there.

## Definition of done

- `make check` passes.
- Notable changes are listed under "Unreleased" in `CHANGELOG.md`, and `docs/features.md` describes the app as it is after the change.
- Architectural decisions are recorded under the next number in `docs/decisions/`.
- The commit title describes the resulting behaviour, for example "A saved place is found on the map in its own name's language".
- No keys, cookies or `.env` files are committed.

See `CONTRIBUTING.md` and `docs/architecture.md` for details.
