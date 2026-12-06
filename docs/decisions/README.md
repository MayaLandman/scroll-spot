# Architecture decision records

Short notes on the choices that shape the project: the context, what was decided, and what it costs. New decisions get the next number; a reversed decision is marked *Superseded* rather than deleted.

| # | Decision | Status |
|---|---|---|
| [0001](0001-llm-tool-calling.md) | Extract places with an LLM forced to answer through a tool call | Accepted |
| [0002](0002-multi-source-evidence.md) | Combine speech, on-screen text, frames, caption and comments | Accepted |
| [0003](0003-verify-geocoding.md) | Verify every map match instead of trusting it | Accepted |
| [0004](0004-sqlite.md) | SQLite with JSON columns for storage | Accepted |
| [0005](0005-pluggable-llm-backends.md) | Pluggable LLM backends behind one interface | Accepted |
| [0006](0006-google-maps-lists.md) | Reach Google Maps lists through links and the user's own browser | Accepted |
