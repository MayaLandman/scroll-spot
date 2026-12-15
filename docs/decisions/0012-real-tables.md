# 0012. Real tables for what people keep

**Status:** Accepted. Builds on [0007](0007-sqlalchemy-postgres.md).

## Context
Saved places, trips, linked lists and preferences were each one JSON document in a `data` column, beside the few columns needed to look them up. That was quick to build, and each read is validated by the domain's models. But the database knew nothing of what was inside: no constraint could keep a pin whole or a trip's dates in order, nothing could be indexed or queried by its parts, and deleting a person's data meant knowing every table that held some. EDB calls JSON for data with a known shape "the new EAV": the planner has no statistics on it, and rules move from the database into code ([EDB](https://www.enterprisedb.com/blog/postgresql-anti-patterns-unnecessary-jsonhstore-dynamic-columns)).

## Decision
- **An `owners` table** for whoever keeps data (the local user, a guest, an account), made on their first write. Every table of theirs references it with `ON DELETE CASCADE`, so an owner is erased whole.
- **A column for each fact, a table for each list.** A place's sources, its words in each language, its notes in linked lists and what a map says of it; a trip's stops and its destination's names; a linked list's places, titles and the verdicts on the owner's places. Order is kept by `position`.
- **Constraints in the database**: a pin has both coordinates or neither, coordinates in range, both trip dates or neither and in order, a price level from 1 to 4, and the small vocabularies (`lists_by`, `kinds`, a list's `source`).
- **Postgres's advice on types** ([Don't Do This](https://wiki.postgresql.org/wiki/Don't_Do_This)): `text`, not `varchar(n)`; `timestamptz` for times (the domain keeps seconds since the epoch, and repositories convert).
- **Every constraint named** by one naming convention (`pk_`, `fk_`, `ck_`, `ix_`), so a later migration can change it by name.
- **The ids stay.** A saved place's id is a hash of its name and city (so saving it twice finds it), a list's is Google's, and they are in links people keep; new rows of their own have composite keys under their owner thing.
- **JSON only for what is read and written whole and never queried**: an analysis's result and options, a place's weekly hours, the shared result cache and catalog.

The move is migration 0008. It reads the documents as stored (not through the models, so it keeps working as they change), handles every shape the app ever wrote, and builds the tables in one transaction. A SQLite file is copied aside first. On a copy of the real database, every place, trip, list, preference and user came back equal through the repositories (times to the microsecond).

## Consequences
- The database keeps the data whole whatever the code does, and can answer questions about it (places near a point, lists by kind) with indexes.
- Deleting an account is one `DELETE FROM owners`.
- Repositories map between rows and models: more code than one `model_validate`. Updates replace a thing's own rows, which is simple and fine at this size; a busier table would update them in place.
- Google's content is still kept with a place (`saved_place_facts`, a list's places): its separate table, with times and deletion after 30 days, is phase 2 of the infrastructure plan.
