# Evaluation sets

`scrollspot eval` runs the pipeline over labelled posts and reports precision, recall and
F1 of the extracted place names (fuzzy, one-to-one matching).

## Synthetic set (offline, reproducible)

```bash
python scripts/make_synthetic_eval.py examples/eval/synthetic
scrollspot eval examples/eval/synthetic/dataset.jsonl --no-transcribe --report report.json
```

Clips are "top N" title-card reels generated with ffmpeg, with decoy lines (prices,
dishes) that must not be reported as places. Good for checking frame selection, OCR
and prompt changes without network access.

## Real posts

Copy `real.example.jsonl` to `real.jsonl`, replace the example with posts you have
watched, and list every place each one recommends:

```json
{"url": "https://www.tiktok.com/@user/video/123", "places": ["Roscioli", "Giolitti"], "note": "speech only"}
```

Run it before and after changing a prompt, model or frame setting, and keep the change
only if the numbers improve. `--min-f1 0.8` makes the command fail below a threshold,
which is handy in CI.
