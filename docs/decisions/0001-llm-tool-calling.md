# 0001. Extract places with an LLM forced to answer through a tool call

**Status:** Accepted

## Context
The input is messy: half-sentences in a transcript, stylized text overlays, emojis, hashtags, decoy lines such as prices and dish names ("carbonara 16 EUR"). A place is often named in one source and located in another. Rules or a named-entity model would need a separate rule for every creator's style, and would not know that "the gelato place by the Pantheon" is Giolitti.

## Decision
Send all the evidence to a multimodal LLM and require the answer through a `report_places` tool whose input is a JSON schema: name, category, city, country, address hint, timestamp, a short reason, the sources that support it and a confidence score. `tool_choice` forces the call, so there is no free text to parse.

## Consequences
- Output is always structured and validated by Pydantic. A malformed answer is a logged warning, not a crash.
- The `evidence` and `confidence` fields make each result explainable, and feed the confidence filter and the review flags.
- It costs money and time per video. This is mitigated by the result cache, by sending only the frames with new on-screen text, and by a free local backend (ADR 0005).
- Quality has to be measured, not assumed, which is why the evaluation harness exists.
