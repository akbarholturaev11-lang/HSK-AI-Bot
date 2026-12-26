---
name: hsk-ai-lenta-clip
description: "Turns a film or clip the owner gives into parts of Lenta (the serial videos of the learner apps): finds the interesting places, cuts, writes lines and translations, checks, uploads, opens. Use when the owner gives a video for Lenta, asks for a new series or part, or asks to change or hide one."
---

# HSK AI · a film for Lenta

The owner gives a video, the agent does everything else and brings it to the learners. One tool does the machine's
work, `scripts/story_part.py`; no client release and no server code is needed for a new series. The rules a part must
meet are in `app/services/story_content.py`; the reasons are in `openspec/changes/story-series-training-hub/design.md`.

## 1. What the owner decides, and what not to ask

- **A video the owner gives is the owner's to use** (decision of 2026-12-26). Do not ask where it is from, who made it
  or for a licence, and do not hold a part back for that. `source` stays empty and the learner sees no name.
- If the owner names a maker or a licence that asks to be named (CC BY), write them into `source`: the learner sees them.
- If the picture itself carries somebody else's mark (a studio logo, a channel name), say so in one sentence in the
  report, because a complaint can take the app out of a store. It is information, not a condition.
- **Giving the video is the word to bring it out.** The agent opens the parts itself when `check` is silent, and
  releases them like any other tested change (`AGENTS.md`). The owner may ask to see them first: then they stay hidden.
- **Never commit the film**: this repository is public. Work files stay in `output/story-media`, which Git ignores.

## 2. From a long film to parts

`pip install sherpa-onnx==2.0.4 numpy pillow` once; `ffmpeg` must be there. Hearing is local and free.

1. `split my-series film.mp4` hears the whole film, finds where the picture changes, and writes
   `output/story-media/work/my-series/plan.json`: the parts with the most talk, feeling and movement, 25–45 seconds
   each, cut between two sentences, with an open end where there is one. It prints them, what it leaves out, and the
   share of new words by level. Choose the level (at least half of the words belong to it) and split again with
   `--level hsk2 --level nhsk2`, so that parts too hard for it are left out.
2. **Read the plan as a viewer.** The machine measures, the agent understands: does each part make one scene, does the
   story still hold without what was left out, does each end make one want the next? Move `from` and `to`, take a part
   out, or put a lost scene back in `plan.json`. `look film.mp4` draws frames with times.
3. `make my-series film.mp4 --level hsk2 --level nhsk2` cuts every part and writes its lines, words and pinyin, hidden.
   A wide or tall picture loses its edges; `--crop W:H:X:Y` chooses what stays, `--whole` keeps all of it on a blurred
   copy of itself. **Look at the posters.** Chinese subtitles burnt into the picture are cropped away when possible.
   More film for a series that exists: the same two commands, the numbers go on. `--first N` makes hidden parts again.
4. Edit `app/course_content/stories/my-series.json`:
   - correct what was misheard and where words were split wrongly: read the line, then the frames around it;
   - `zh` and `title`;
   - `tr` of every line, `g` of every word (its short meaning **in this line**) in uz, ru and tj;
   - one to three `ask` per line: a question a learner really has about this line, and its answer;
   - a word the dictionary does not have needs `p` (pinyin) and `m` (meaning) as well;
   - `check`: three to five words of the part, the asked one first, no two with the same short meaning;
   - `end`: the question that makes the next part wanted. The last part of a series needs none.
5. `check my-series all` names what is missing. Repeat until it is silent, then read every line once more.
6. `publish my-series all` uploads the video, its light copy for a slow connection and the poster, reads each back from
   `https://media.hskai.app` as a phone does, and saves the file. It needs the environment's network secret for
   `api.cloudflare.com`; without it ask with `request_credential`, never for a key in the chat.
7. `show my-series all` opens the parts. Run `tests/test_story_content.py`, commit, release.

A short clip is one part: `cut` and `draft` instead of `split` and `make`, then the same way from step 4.

The app is for everybody, children too: leave out scenes of cruelty, sex or insult; tell the owner which.
Texts follow the language rules of `AGENTS.md`: human Uzbek (Latin, o‘ g‘ ’), Russian and Tajik, short, no filler.

## 3. Changing and taking away

- A text: edit the file, `check`, commit. Learners get it after the deploy, at the next opening of Lenta.
- The media: `cut` and `publish` again; the new file gets a new name, so no cache shows the old one.
- Hide at once: `"hidden": true` on the part or the series. Do this first when somebody complains, then ask.
- The number of a part and the id of a series never change: learners' progress is kept under them.

## 4. Report

Say what is out (series, parts, seconds, level, share of new words), what of the film was left out and why, which
words or tones you were not sure about, and where the owner can watch it.
