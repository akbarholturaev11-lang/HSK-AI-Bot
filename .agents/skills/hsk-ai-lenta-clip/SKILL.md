---
name: hsk-ai-lenta-clip
description: "Puts a video clip the owner found into Lenta (the serial videos of the learner apps): rights, cutting, lines, translations, check, upload, release. Use when the owner gives a video file or a link for Lenta, asks for a new series or part, or asks to change or hide one."
---

# HSK AI · a clip for Lenta

The owner finds the clip, the agent does the rest with one tool, `scripts/story_part.py`. No client
release and no server code is needed for a new series. The rules a part must meet are in
`app/services/story_content.py`; the reasons are in `openspec/changes/story-series-training-hub/design.md`.

## 1. Before anything: may we show it?

A paid app shows this clip to many people, so "it is on YouTube" is not a right to use it. Accept only:

- the owner's own film, or the written permission of the person who made it;
- a licence that allows changing and commercial use: CC0, CC BY, CC BY-SA (not NC, not ND);
- a work in the public domain **in the version that is used** (an old tale is free, its new cartoon is not).

Ask the owner for three facts: where it is from, who made it, what allows us to use it. They go into
`source` and the learner sees the maker's name. Without them the part cannot be published, and that check
is not to be worked around. Do not download from a site that forbids it (YouTube, Bilibili, Douyin); ask
the owner for the file or for a permitted download. **Never commit the raw clip**: this repository is
public. Work files stay in `output/story-media`, which Git ignores.

## 2. Is it a good clip?

- Chinese speech that can be understood, one speaker at a time, little music under the voice.
- At least half of the words belong to the level or below. `draft` and `check` print the share of new words.
- No Chinese or other subtitles burnt into the picture; a crop may cut them off.
- Nothing violent, sexual, political or insulting; children use the app.
- For a series: parts of 25–45 seconds (10–75 are accepted), each one stopping where the learner wants to know more.

If it fails, tell the owner in one sentence why, and what kind of clip would pass.

## 3. The steps

`pip install sherpa-onnx==2.0.4 numpy pillow` once; `ffmpeg` must be there. Hearing is local and free.

1. `look raw.mp4` draws frames with times and prints what is said. Choose the parts: a whole thought, a
   cliffhanger at the end, no cut inside a word.
2. `cut my-series 1 raw.mp4 --from 0:12.4 --to 0:48.9`. A wide or tall picture loses its edges;
   `--crop W:H:X:Y` chooses what stays, `--whole` keeps all of it on a blurred copy of itself. **Look at the poster.**
3. `draft my-series 1 --level hsk2 --level nhsk2` writes the lines, times, words and pinyin, hidden.
4. Edit `app/course_content/stories/my-series.json`:
   - correct what was misheard and where words were split wrongly: read the line, then the frames around it;
   - `zh`, `title`, `source`;
   - `tr` of every line, `g` of every word (its short meaning **in this line**) in uz, ru and tj;
   - one to three `ask` per line: a question a learner really has about this line, and its answer;
   - a word the dictionary does not have needs `p` (pinyin) and `m` (meaning) as well;
   - `check`: three to five words of the part, the asked one first, no two with the same short meaning;
   - `end`: the question that makes the next part wanted. The last part of a series needs none.
5. `check my-series 1` names what is missing. Repeat until it is silent.
6. `publish my-series 1 --bucket NAME` gives the media its final names, uploads them and saves the file.
   The part is still hidden: only the accounts of `COURSE_STORIES_ALLOWLIST` see it.
7. Commit, push, and give the owner the title and the part to look at in the app. **A person who knows Chinese
   reads every line.** Say which words or tones you were not sure about.
8. After the owner's word: `show my-series 1`, commit, push. Every part has its own `show`.

A series lives in the repository, so learners get it when the change reaches `main` and the server has
deployed; pushing there needs the owner's word like any other change.

Texts follow the language rules of `AGENTS.md`: human Uzbek (Latin, o‘ g‘ ’), Russian and Tajik, short, no filler.

## 4. Changing and taking away

- A text: edit the file, `check`, commit. Learners get it after the deploy, at the next opening of Lenta.
- The media: `cut` and `publish` again; the new file gets a new name, so no cache shows the old one.
- Hide at once: `"hidden": true` on the part or the series. Do this first when a rights holder complains, then ask.
- The number of a part and the id of a series never change: learners' progress is kept under them.

## 5. Report

Say what was made (series, parts, seconds, level, share of new words), whose clip it is and under which right,
what `check` said, what the owner must look at, and what is still hidden.
