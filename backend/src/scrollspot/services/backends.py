"""Choosing the LLM backend and building its extractor and web researcher."""

from __future__ import annotations

from scrollspot.adapters.llm.base import Extractor
from scrollspot.adapters.llm.claude_api import ClaudeExtractor
from scrollspot.adapters.llm.translate import FastModel
from scrollspot.core.config import Settings
from scrollspot.domain.ports import PlaceResearcher


def resolve_backend(settings: Settings) -> str:
    """`auto` tries, in order: the Claude API (if a key is set), Claude Code signed in with
    a Claude plan, then a free local model in Ollama."""
    from scrollspot.adapters.llm.claude_code import claude_cli
    from scrollspot.adapters.llm.ollama import ollama_running

    if settings.backend != "auto":
        return settings.backend
    if settings.anthropic_api_key:
        return "api"
    if claude_cli():
        return "claude-code"
    if ollama_running(settings.ollama_url):
        return "ollama"
    raise ValueError(
        "No LLM backend available. Use one of: ANTHROPIC_API_KEY in .env (api), "
        "Claude Code signed in with a Claude plan (claude-code), or a free local "
        "model with Ollama (ollama). See the README."
    )


def make_researcher(settings: Settings) -> PlaceResearcher | None:
    """Web research needs a model with web search: the Claude API or Claude Code."""
    from scrollspot.adapters.llm.claude_code import claude_cli
    from scrollspot.adapters.llm.research import ClaudeApiResearcher, ClaudeCodeResearcher

    match resolve_backend(settings):
        case "api" if settings.anthropic_api_key:
            return ClaudeApiResearcher(settings.anthropic_api_key, settings.model)
        case "claude-code" if cli := claude_cli():
            return ClaudeCodeResearcher(cli, settings.claude_code_model)
    return None


def make_extractor(settings: Settings, *, fast: bool = False) -> Extractor:
    """Pick the LLM backend (see `resolve_backend`). `fast` picks its quicker model, for
    reading a description while the video itself is still being analysed."""
    from scrollspot.adapters.llm.claude_code import ClaudeCodeExtractor
    from scrollspot.adapters.llm.ollama import OllamaExtractor

    s = settings
    backend = resolve_backend(s)
    match backend:
        case "api":
            if not s.anthropic_api_key:
                raise ValueError("ANTHROPIC_API_KEY is not set; add it to .env")
            return ClaudeExtractor(
                s.anthropic_api_key,
                s.fast_model if fast else s.model,
                max_images=s.max_images,
                language=s.output_language,
            )
        case "claude-code":
            return ClaudeCodeExtractor(
                s.claude_code_fast_model if fast else s.claude_code_model,
                max_images=s.max_images,
                language=s.output_language,
            )
        case "ollama":
            return OllamaExtractor(
                s.ollama_model,
                base_url=s.ollama_url,
                max_images=s.ollama_max_images,
                language=s.output_language,
            )
    raise ValueError(f"unknown backend {backend!r}; use api, claude-code, ollama or auto")


def make_translator(settings: Settings) -> FastModel | None:
    """The fast model of the chosen backend, for translating saved places' texts and
    categorising places. None when the backend can't (a local Ollama model is too weak to
    trust with this)."""
    from scrollspot.adapters.llm.claude_code import claude_cli
    from scrollspot.adapters.llm.translate import ClaudeApiTranslator, ClaudeCodeTranslator

    try:
        backend = resolve_backend(settings)
    except ValueError:  # no LLM at all: the app still runs, texts stay as saved
        return None
    match backend:
        case "api" if settings.anthropic_api_key:
            return ClaudeApiTranslator(settings.anthropic_api_key, settings.fast_model)
        case "claude-code" if cli := claude_cli():
            return ClaudeCodeTranslator(cli, settings.claude_code_fast_model)
    return None
