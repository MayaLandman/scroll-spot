# 0002. Combine speech, on-screen text, frames, caption and comments

**Status:** Accepted

## Context
Creators name places in different ways: some only say them, some only show a title card, some put the list in the caption, and sometimes the only correct name is in a comment correcting the creator. Any single source misses places, and each one makes its own kind of mistake: Whisper mishears foreign names, OCR misreads stylized fonts.

## Decision
Collect every source and let the model cross-check them:
- **Speech:** faster-whisper with voice activity detection, so music-only parts do not produce invented text.
- **Frames:** one per scene change and at least one every few seconds, then near-duplicates removed by counting strongly changed pixels in small grayscale thumbnails. This keeps a frame whose only change is a new title.
- **On-screen text:** RapidOCR on every kept frame. The OCR text also ranks which frames are worth sending as images (*novelty ranking*).
- **Caption, hashtags, location tag and top comments** from the post metadata.

## Consequences
- Each place records which sources support it, so a place seen in two sources is more trustworthy than one seen in a single source.
- Media processing is the slowest stage, so transcription and frames + OCR run in parallel, and each one is optional and fails soft.
- More evidence means more tokens. Frame deduplication and novelty ranking keep the image count low.

## Hebrew (2026-12)
The general readers are weak in Hebrew, so it has its own, both optional and free: a Whisper model trained on Hebrew, used once the general one has told the language, and Tesseract for the text on the screen. The primary OCR finds the lines and Tesseract reads them one by one, as reading whole frames it took the picture for letters. The measurements are in the README, under "Hebrew videos".
