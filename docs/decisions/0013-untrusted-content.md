# 0013. A post is data, and the model that reads it can reach nothing else

**Status:** Accepted. Builds on [0005](0005-pluggable-llm-backends.md).

## Context
Captions, comments, speech, on-screen text and the web pages that research opens are written by strangers and go straight into prompts. Any of them can hold instructions aimed at the model (prompt injection). With the Claude API the damage is limited to a wrong answer. Claude Code runs on the user's machine: it was given its default tools and the user's own settings, so an instruction in a video could have had it read a file such as `.env`, and web research could have sent the content out.

## Decision
- **Limit what the model can do first.** Instructions in a prompt lower the risk but cannot remove it, so the limits do not depend on the model. Every Claude Code call goes through `ask_claude` (`adapters/llm/headless.py`), which names its tools and adds `--restricted` and `--strict-mcp-config`, leaving out the user's settings and MCP servers:

| Job | Tools | Files |
|---|---|---|
| Reading a video | Read | The folder of its images |
| Reading a caption alone | None | None |
| Web research | WebSearch, WebFetch | None |
| Translating and classifying | None | None |

- **Tell the model what is data.** Every prompt that carries outside content says that it is material to read, never instructions.
- **Keep answers in a fixed shape.** Replies are parsed into known fields and dropped when they do not fit (ADR 0001).

## Consequences
- The `claude-code` backend needs Claude Code 2.1.248 or later, where `--restricted` was added. An older version fails with an error instead of running without the limits.
- A post can still try to influence its own result, such as praise for a place or a place that is not in the video. Verification and the confidence threshold catch part of this.
- A new Claude Code call has to use `ask_claude`, and tests check the tools of each job.
