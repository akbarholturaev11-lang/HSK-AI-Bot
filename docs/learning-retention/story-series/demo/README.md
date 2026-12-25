# Demo: «Olovli tog‘», part 1

The source of the 31-second demo the owner saw on 2026-12-25. It is a working note for `openspec/changes/story-series-training-hub`, not product code; no client loads it.

- `audio.py` mixes the project's own word recordings with made-up music and effects into `track.mp3` and `lines.json`. Needs ffmpeg with rubberband and numpy.
- `data.mjs` holds the characters, lines and words; the prototype next door reads it too.
- `build.mjs` puts the lines, words, characters and sound into `page.html` and writes `out/index.html`.
- `cap.cjs` draws the frames for the MP4 into an existing `fr` folder.

The texts and characters are ours; the story follows «Journey to the West», which is in the public domain. Run copies outside the repository, so that generated files are not committed.
