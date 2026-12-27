"""Optional offline Hebrew recognition. The primary OCR finds the lines of text but knows no
Hebrew letters, so each line it finds is cut out, cleaned and read by Tesseract. Reading
whole frames, Tesseract took the picture behind a title for letters."""

from __future__ import annotations

import json
import logging
import re
import subprocess
import tempfile
from collections.abc import Sequence
from pathlib import Path

from PIL import Image, ImageOps

from scrollspot.adapters.media.ocr import Box
from scrollspot.domain.models import Frame

log = logging.getLogger(__name__)

_WORKER = """
const {createWorker,PSM} = require("tesseract.js");
const files = JSON.parse(require("fs").readFileSync(0,"utf8"));
(async () => {
 const w = await createWorker("heb",1,{langPath:process.cwd(),gzip:false,cacheMethod:"none"});
 try {
   await w.setParameters({tessedit_pageseg_mode:PSM.SINGLE_LINE});
   for(const path of files){
     const {data} = await w.recognize(path);
     console.log(JSON.stringify(data.confidence >= 55 ? data.text.trim() : ""));
   }
 } finally { await w.terminate(); }
})().catch(()=>process.exit(1));
"""


MARGIN = 8
BRIGHT = 200
"""Titles on videos are near white, and come out black on white. Dark ones on a white label
come out white on black, which Tesseract reads as well."""


def _lines(path: Path, boxes: Sequence[Box]) -> list[Image.Image]:
    """The lines of text in a frame, black and white, without the picture behind them."""
    with Image.open(path) as source:
        image = source.convert("RGB")
    lines = []
    for left, top, right, bottom in boxes:
        box = (
            max(0, left - MARGIN),
            max(0, top - MARGIN),
            min(image.width, right + MARGIN),
            min(image.height, bottom + MARGIN),
        )
        line = image.crop(box).convert("L").point(lambda v: 0 if v > BRIGHT else 255)
        lines.append(ImageOps.expand(line, 12, 255))
    return lines


def enrich_hebrew(
    frames: Sequence[Frame], boxes: Sequence[Sequence[Box]], folder: Path | None
) -> None:
    """Add the Hebrew text of each frame, read where the primary OCR found text in it."""
    if not folder or not frames:
        return
    try:
        root = folder.expanduser().resolve()
        if not (root / "heb.traineddata").is_file():
            log.warning("Missing Hebrew language data, retaining primary OCR")
            return
        with tempfile.TemporaryDirectory(prefix="scrollspot_he_") as tmp:
            owners: list[Frame] = []
            files: list[str] = []
            for frame, found in zip(frames, boxes, strict=True):
                for line in _lines(frame.path, found):
                    file = Path(tmp) / f"{len(files)}.png"
                    line.save(file)
                    owners.append(frame)
                    files.append(str(file))
            if not files:
                return
            proc = subprocess.run(
                ["node", "-e", _WORKER],
                cwd=root,
                input=json.dumps(files),
                capture_output=True,
                text=True,
                check=True,
                timeout=min(120, 10 + len(files)),
            )
        texts = [json.loads(row) for row in proc.stdout.split("\n") if row]
        if len(texts) != len(files):
            return
        for frame, text in zip(owners, texts, strict=True):
            parts = frame.ocr_text.split(" | ") if frame.ocr_text else []
            if isinstance(text, str) and len(re.findall("[א-ת]", text)) >= 3 and text not in parts:
                frame.ocr_text = " | ".join([*parts, text])
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        log.warning("Hebrew OCR failed (%s), retaining primary OCR", type(exc).__name__)
