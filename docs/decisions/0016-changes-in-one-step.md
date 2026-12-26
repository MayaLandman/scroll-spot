# 0016. A trip or a list is changed in one step, on the row as it is

**Status:** Proposed. Builds on [0012](0012-real-tables.md).

## Context
Services read a trip or a linked list, asked a model or a map, and saved the whole object they had read. The answer takes seconds, and whatever was saved meanwhile was lost: notes typed while a cover was chosen, or "not for this list" while the lists were read.

## Decision
- **`TripRepository.change` and `GoogleListRepository.change` read, change and write one row in a transaction.** The row is held meanwhile: with `FOR UPDATE` on Postgres, and on SQLite, which has no row locks, by writing the row as it is first.
- **A model or the network is asked before, never inside.** Only what was learned is then written, and only if it still applies.
- **`save` is for a new trip or list**, not for one that was read earlier.

## Consequences
- Two changes at once to different fields are both kept. Two changes to the same field still end with the later one.
- A change waits for another to the same row, for milliseconds. On SQLite it waits for any other write, as every write there does.
