# Prototype: Trenirovka and Lenta

The clickable mock for `openspec/changes/story-series-training-hub`, approved by the owner on 2026-12-25 with one change: nothing is drawn over the orb of the voice card. Not product code; no client loads it. Numbers of waiting words, word states and limits in it are samples.

- `mock.html` is the source, with marks for icons, characters and data.
- `build.mjs` holds the picture signs and fills the page from the demo part and the dictionary assets of the app: `node build.mjs <track.mp3> <output.html>`. The track comes from `../demo/audio.py`.
