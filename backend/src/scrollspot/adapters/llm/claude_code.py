"""Extraction through the local Claude Code CLI (`claude -p`), using a Claude plan login.

This lets people who have Claude Code signed in with a Claude subscription run
scrollspot without creating an API key: usage counts against their plan's limits.
Claude Code reads the frame images itself with its Read tool, which reaches only the
folder they are in, and answers with a single JSON object that follows the same schema as
the API backend.
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
from collections.abc import Sequence

from scrollspot.adapters.llm.base import LANGUAGE_NAMES, parse_json_object
from scrollspot.adapters.llm.headless import Runner, ask_claude
from scrollspot.adapters.llm.prompts import REPORT_TOOL, SYSTEM_PROMPT, build_evidence_text
from scrollspot.domain.models import Extraction, Frame, Place, Post, Transcript

log = logging.getLogger(__name__)


def claude_cli() -> str | None:
    return shutil.which("claude")


class ClaudeCodeExtractor:
    def __init__(
        self,
        model: str = "sonnet",
        *,
        max_images: int = 20,
        language: str = "en",
        cli: str | None = None,
        runner: Runner = subprocess.run,
        timeout: int = 900,
    ) -> None:
        cli = cli or claude_cli()
        if not cli:
            raise ValueError(
                "Claude Code CLI not found. Install it and sign in with `claude`, "
                "or set ANTHROPIC_API_KEY to use the API instead."
            )
        self.cli = cli
        self.model = model
        self.max_images = max_images
        self.language = LANGUAGE_NAMES.get(language, language)
        self.runner = runner
        self.timeout = timeout

    def build_prompt(
        self,
        post: Post,
        transcript: Transcript | None,
        frames: Sequence[Frame],
        images: Sequence[Frame],
    ) -> str:
        instructions = SYSTEM_PROMPT.format(language=self.language).replace(
            "Report the result by calling the report_places tool exactly once.",
            "Read every frame image listed below with the Read tool before answering.",
        )
        listing = "\n".join(
            f"- {f.path.resolve()}"
            + (f"  (at {f.timestamp:.1f}s)" if f.timestamp is not None else "")
            for f in images
        )
        schema = json.dumps(REPORT_TOOL["input_schema"], ensure_ascii=False)
        return (
            f"{instructions}\n\n{build_evidence_text(post, transcript, frames)}\n\n"
            f"FRAME IMAGES:\n{listing or '(none)'}\n\n"
            "Answer with ONLY one JSON object (no prose, no code fence) that matches this "
            f"JSON schema:\n{schema}\n"
        )

    def extract(
        self, post: Post, transcript: Transcript | None, frames: Sequence[Frame]
    ) -> Extraction:
        from scrollspot.adapters.media.ocr import novelty_order

        images = novelty_order(frames, self.max_images)
        reply, usage = ask_claude(
            self.build_prompt(post, transcript, frames, images),
            cli=self.cli,
            model=self.model,
            runner=self.runner,
            timeout=self.timeout,
            tools=("Read",) if images else (),
            folders=sorted({str(f.path.resolve().parent) for f in images}),
        )
        data = parse_json_object(reply)

        places = []
        for raw in data.get("places", []):
            try:
                places.append(Place.model_validate(raw))
            except ValueError as exc:
                log.warning("dropping malformed place %r: %s", raw, exc)
        return Extraction(summary=data.get("summary", ""), places=places, usage=usage)
