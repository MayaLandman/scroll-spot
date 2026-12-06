"""Claude API backend.

The model gets text (caption, transcript, OCR) for the whole post, plus the frames as
images. Long posts are split into several calls over consecutive groups of frames, so a
20-place listicle is not squeezed into one context; the per-call results are merged.
Structured output is enforced through a single forced tool call.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from scrollspot.adapters.llm.base import (
    LANGUAGE_NAMES,
    Extraction,
    encode_image,
    image_groups,
    merge_places,
)
from scrollspot.adapters.llm.prompts import REPORT_TOOL, SYSTEM_PROMPT, build_evidence_text
from scrollspot.domain.models import Frame, LLMUsage, Place, Post, Transcript

log = logging.getLogger(__name__)


class ClaudeExtractor:
    def __init__(
        self,
        api_key: str | None,
        model: str = "claude-sonnet-5-5",
        *,
        max_images: int = 20,
        language: str = "en",
        client: Any | None = None,
        max_parallel: int = 3,
    ) -> None:
        if client is None:
            import anthropic

            if not api_key:
                raise ValueError("ANTHROPIC_API_KEY is not set")
            client = anthropic.Anthropic(api_key=api_key)
        self.client: Any = client
        self.model = model
        self.max_images = max_images
        self.language = LANGUAGE_NAMES.get(language, language)
        self.max_parallel = max_parallel

    def _call(self, text: str, images: Sequence[Frame]) -> Extraction:
        content: list[dict[str, Any]] = [{"type": "text", "text": text}]
        for frame in images:
            label = f"{frame.timestamp:.1f}s" if frame.timestamp is not None else frame.path.stem
            content.append({"type": "text", "text": f"Frame at {label}:"})
            content.append(encode_image(frame))
        response = self.client.messages.create(
            model=self.model,
            max_tokens=8000,
            system=SYSTEM_PROMPT.format(language=self.language),
            tools=[REPORT_TOOL],
            tool_choice={"type": "tool", "name": REPORT_TOOL["name"]},
            messages=[{"role": "user", "content": content}],
        )
        raw_usage = getattr(response, "usage", None)
        usage = LLMUsage(
            backend="api",
            model=self.model,
            calls=1,
            input_tokens=getattr(raw_usage, "input_tokens", 0) or 0,
            output_tokens=getattr(raw_usage, "output_tokens", 0) or 0,
        )
        for block in response.content:
            if getattr(block, "type", None) == "tool_use":
                data = block.input or {}
                places = []
                for raw in data.get("places", []):
                    try:
                        places.append(Place.model_validate(raw))
                    except ValueError as exc:
                        log.warning("dropping malformed place %r: %s", raw, exc)
                return Extraction(summary=data.get("summary", ""), places=places, usage=usage)
        log.warning("model returned no tool call (stop_reason=%s)", response.stop_reason)
        return Extraction(usage=usage)

    def extract(
        self, post: Post, transcript: Transcript | None, frames: Sequence[Frame]
    ) -> Extraction:
        from scrollspot.adapters.media.ocr import novelty_order

        groups = image_groups(frames, self.max_images)
        if len(groups) <= 1:
            images = novelty_order(frames, self.max_images)
            return self._call(build_evidence_text(post, transcript, frames), images)

        def run(i: int) -> Extraction:
            part = (
                f"This is part {i + 1} of {len(groups)}: the images below are a consecutive "
                "slice of the video. Report the places visible or mentioned in this slice, "
                "using the full transcript and OCR for context."
            )
            images = novelty_order(groups[i], self.max_images)
            return self._call(build_evidence_text(post, transcript, frames, part=part), images)

        with ThreadPoolExecutor(max_workers=self.max_parallel) as pool:
            results = list(pool.map(run, range(len(groups))))
        summary = next((r.summary for r in results if r.summary), "")
        usage = None
        for r in results:
            if r.usage:
                usage = r.usage if usage is None else usage.add(r.usage)
        return Extraction(
            summary=summary, places=merge_places([r.places for r in results]), usage=usage
        )
