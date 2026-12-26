# Evaluation sets

`scrollspot eval` runs the pipeline over labelled posts and reports precision, recall and
F1 of the extracted place names (fuzzy, one-to-one matching), and how many places were
pinned at the right branch.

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

A name alone measures identification. To measure the branch too, give a place the pin you
checked yourself, on Google Maps or the venue's own site and never from ScrollSpot's answer:

```json
{"url": "https://www.tiktok.com/@user/video/456", "language": "he", "places": [
  {"name": "מיזנון", "aliases": ["Miznon"], "lat": 32.0719, "lon": 34.7702,
   "verified": "https://example.com/branches"}]}
```

(on one line in the file; the pin above is only an example). `aliases` are the names it may
be reported by in another script, and `language` gives each language its own numbers. A place
counts as right when its pin is within 150 metres and not approximate. One that was missed
counts as wrong.

**How many posts.** Every share is printed with its 95% interval. The target of 95% is shown
only when the interval's low end reaches it: at least 73 places without a single mistake,
or 173 with three. Take posts at random, not the ones that worked, and keep
some aside that no prompt was tuned on.

Run it before and after changing a prompt, model or frame setting, and keep the change
only if the numbers improve. `--min-f1 0.8` makes the command fail below a threshold,
which is handy in CI.
