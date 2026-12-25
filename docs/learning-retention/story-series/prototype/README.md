# Prototype: Trenirovka and Lenta

The clickable mock for `openspec/changes/story-series-training-hub`, first round, 2026-12-25. Not product code; no client loads it. Numbers of waiting words, word states and limits in it are samples.

- `mock.html` is the source, with marks for icons, characters and data.
- `build.mjs` fills it from the app's own characters and the demo part: `node build.mjs <track.mp3> <output.html>`. The track comes from `../demo/audio.py`.
