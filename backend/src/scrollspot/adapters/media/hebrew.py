"""Optional offline Hebrew recognition. Reuse one Tesseract worker per batch."""

from __future__ import annotations

import json
import logging
import re
import subprocess
from collections.abc import Sequence
from pathlib import Path

from scrollspot.domain.models import Frame

log = logging.getLogger(__name__)

_WORKER = """
const {createWorker,PSM} = require("tesseract.js");
const files = JSON.parse(require("fs").readFileSync(0,"utf8"));
(async () => {
 const w = await createWorker("heb",1,{langPath:process.cwd(),gzip:false,cacheMethod:"none"});
 try {
   await w.setParameters({tessedit_pageseg_mode:PSM.SPARSE_TEXT});
   for(const path of files){
     const {data} = await w.recognize(path, {}, {blocks:true});
     const lines = (data.blocks||[]).flatMap(b=>b.paragraphs.flatMap(p=>p.lines))
       .filter(l=>l.confidence>=55).map(l=>l.text.trim());
     console.log(JSON.stringify(lines));
   }
 } finally { await w.terminate(); }
})().catch(()=>process.exit(1));
"""


def enrich_hebrew(frames: Sequence[Frame], folder: Path | None) -> None:
    if not folder or not frames:
        return
    try:
        root = Path(folder).resolve()
        if not (root / "heb.traineddata").is_file():
            log.warning("Missing Hebrew language data, retaining primary OCR")
            return
        proc = subprocess.run(
            ["node", "-e", _WORKER],
            cwd=root,
            input=json.dumps([str(f.path.resolve()) for f in frames]),
            capture_output=True,
            text=True,
            check=True,
            timeout=min(120, 10 + len(frames) * 3),
        )
        rows = [json.loads(line) for line in proc.stdout.splitlines()]
        if len(rows) != len(frames):
            return
        for frame, lines in zip(frames, rows, strict=True):
            if not isinstance(lines, list):
                continue
            parts = [frame.ocr_text] if frame.ocr_text else []
            for line in lines:
                if (
                    isinstance(line, str)
                    and len(re.findall("[א-ת]", line)) >= 3
                    and line not in parts
                ):
                    parts.append(line)
            frame.ocr_text = " | ".join(parts)
    except (OSError, subprocess.SubprocessError, ValueError):
        log.warning("Hebrew OCR unavailable, retaining primary OCR")
