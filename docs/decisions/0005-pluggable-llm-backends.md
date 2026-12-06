# 0005. Pluggable LLM backends behind one interface

**Status:** Accepted

## Context
Different users have different constraints: a developer with an API key, someone with a Claude subscription but no API key, someone who wants it free and fully local. Tying the project to one provider would also make tests depend on the network.

## Decision
Every backend implements the same `extract(post, transcript, frames)` method and returns the same `Extraction` with usage and cost:
- **api:** the Claude API with a forced tool call (ADR 0001).
- **claude-code:** the `claude` CLI in headless mode with JSON output, on the user's own plan login.
- **ollama:** a local model with structured outputs constrained by the same JSON schema.

`auto` picks the first one available, in that order. A missing key fails fast, before a minute of downloading and transcribing.

## Consequences
- The rest of the pipeline does not know which model ran.
- Tests use fake clients; quality differences between backends are measured with the evaluation harness, not guessed.
- The subscription-based backend is for personal use only. A public deployment uses the API backend.
