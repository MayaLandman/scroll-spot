"""Generate a small synthetic evaluation set: "top N" reels made of title cards.

Each clip shows one place name per shot on a coloured background, sometimes with a
decoy line (a price or a dish) that must NOT be reported as a place. Captions go in
sidecar .txt files. Useful to test frame selection, OCR and extraction end to end
without downloading anything:

    python scripts/make_synthetic_eval.py examples/eval/synthetic
    scrollspot eval examples/eval/synthetic/dataset.jsonl --no-transcribe
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from string import capwords

from scrollspot.adapters.media.ffmpeg import ffmpeg_exe

POSTS = [
    (
        "rome_top3",
        "Top 3 food spots in Rome #rome #foodie",
        ["ROSCIOLI", "PIZZARIUM BONCI", "GIOLITTI"],
        ["carbonara 16 EUR", "pizza al taglio"],
    ),
    (
        "barcelona_cafes",
        "My favourite cafes in Barcelona #barcelona #coffee",
        ["SATAN'S COFFEE CORNER", "NOMAD COFFEE LAB", "FEDERAL CAFE"],
        ["flat white 3.5 EUR"],
    ),
    (
        "paris_bakeries",
        "4 bakeries worth the queue in Paris #paris",
        ["DU PAIN ET DES IDEES", "POILANE", "BOULANGERIE UTOPIE", "MAISON LANDEMAINE"],
        [],
    ),
]
COLORS = ["0x334455", "0x553344", "0x335544", "0x444433"]


WIDTH = 720


def fit(text: str, size: int, margin: int = 60) -> int:
    """Largest font size up to `size` that keeps the line inside the frame.

    Capital letters in the default font are about 0.62 of the font size wide.
    """
    return min(size, int((WIDTH - margin) / (0.62 * len(text))))


def make_clip(out: Path, names: list[str], decoys: list[str]) -> None:
    shot = 3
    filters = []
    for i, name in enumerate(names):
        a, b = i * shot, (i + 1) * shot - 0.01
        title = f"{i + 1}. {name.replace(chr(39), '')}"
        filters.append(
            f"drawtext=text='{title}':fontsize={fit(title, 56)}:fontcolor=white:"
            f"x=(w-tw)/2:y=560:enable='between(t,{a},{b})'"
        )
        if i < len(decoys):
            filters.append(
                f"drawtext=text='{decoys[i]}':fontsize={fit(decoys[i], 40)}:fontcolor=yellow:"
                f"x=(w-tw)/2:y=700:enable='between(t,{a},{b})'"
            )
    duration = shot * len(names)
    color = COLORS[len(names) % len(COLORS)]
    subprocess.run(
        [
            ffmpeg_exe(),
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=c={color}:s={WIDTH}x1280:d={duration}",
            "-vf",
            ",".join(filters),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(out),
        ],
        check=True,
    )


def main(target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    lines = []
    for slug, caption, names, decoys in POSTS:
        clip = target / f"{slug}.mp4"
        make_clip(clip, names, decoys)
        clip.with_suffix(".txt").write_text(caption, encoding="utf-8")
        lines.append(
            json.dumps({"video": clip.name, "places": [capwords(n.lower()) for n in names]})
        )
    (target / "dataset.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(lines)} clips and dataset.jsonl to {target}")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "examples/eval/synthetic"))
