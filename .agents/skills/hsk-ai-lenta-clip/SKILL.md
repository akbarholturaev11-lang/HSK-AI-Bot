---
name: hsk-ai-lenta-clip
description: "Turns a film or clip the owner gives into parts of Lenta (the serial videos of the learner apps): finds the interesting places, cuts, writes lines and translations, checks, uploads, opens. Use when the owner gives a video for Lenta, asks for a new series or part, or asks to change or hide one."
---

# HSK AI · a film for Lenta

The owner gives a video, the agent does everything else and brings it to the learners. One tool does the machine's
work, `scripts/story_part.py`; no client release and no server code is needed for a new series. The rules a part must
meet are in `app/services/story_content.py`; the reasons are in `openspec/changes/story-series-training-hub/design.md`.

## 1. What the owner decides, and what not to ask

- **A video the owner gives is confirmed by giving it** (decision of 2026-12-26, repeated the same day): the owner
  answers for the right to use it. Do not ask where it is from, who made it or for a licence, do not hold a part back
  for that, and do not warn about it in reports. `source` stays empty and the learner sees no name.
- If the owner names a maker or a licence that asks to be named (CC BY), write them into `source`: the learner sees them.
- **Giving the video is the word to bring it out.** The agent opens the parts itself when `check` is silent, and
  releases them like any other tested change (`AGENTS.md`). The owner may ask to see them first: then they stay hidden.
- **Never commit the film**: this repository is public. Work files stay in `output/story-media`, which Git ignores.

## 2. From a long film to parts

`pip install sherpa-onnx==2.0.4 numpy pillow` once; `ffmpeg` must be there. Hearing is local and free.

1. Inspect the final scenes with `look film.mp4` before planning. **The last learner frame stops at the
   end of the story, never the end of the credits.** The owner corrected this on 2026-12-27: end credits,
   credit-only animations, names, production roles and end-card graphics are not Lenta study material.
   If credits start while dialogue is still spoken, keep that original dialogue and cover only the inspected
   credit pixels until the last spoken story line ends, then cut. Keep the supplied source untouched.
   Record source duration, exact inspected story endpoint and excluded credit interval; use
   `split my-series film.mp4 --story-end <time>` and the same endpoint with `make`.
   A plan covers every frame from zero to that endpoint without gaps, in parts of 60–90 seconds (the owner, 2026-12-27: half a minute was too short
   for a story). The last part may take up to 100 seconds; a film that short stays one part.
   The owner’s 2026-12-27 episode review also excludes non-narrative opening themes, logos and title cards
   where the owner has requested this edit. Preserve narrative openings, even when a song or title appears.
   If there are no closing credits, the story ends with the source. Inspect the first narrative frame and prepare a reviewed source copy from that frame to the story endpoint.
   Record both original source times and the excluded opening/closing intervals. Run split/make on that reviewed
   copy with its duration as --story-end. Keep all narrative scenes, story songs and silence.
2. Read the plan and place boundaries between sentences or at scene changes. Every boundary is shared by two
   neighbouring parts. Never leave gaps, reorder scenes, mute dialogue, replace the original sound or remove
   material because of its words, difficulty, humour, weapons or subject. Only the owner may request an edit.
   `look film.mp4` draws frames with times. Save the source hash and a coverage check in the ignored work folder.
3. `make my-series film.mp4 --level hsk3 --level nhsk3 --whole` prepares every part and its hidden materials.
   Keep the whole original main picture. The owner’s Lenta default removes burnt-in subtitles from the video
   and uses the interactive learning text instead. Inspect and cover only the subtitle region. Do not crop
   the main picture or use generated replacement art.
   For a trimmed or masked intermediate, check that both stream start timestamps agree with the first
   narrative frame. Stream-copy seeking can retain audio pre-roll and shift the picture. When needed,
   decode both streams from the original source at the same inspected timestamp. Verify measured durations
   against the reviewed intervals, and compare original picture and sound near the start, middle and end
   of each main and light asset before publishing. A nominally gapless plan alone is not proof.
   Levels describe the learning materials. The new-word share is reported and never rejects or drops a scene.
   Remove the burnt-in subtitles only in their inspected region during their actual times.
   Keep the whole narrative timeline, main picture and original story sound. Never retain a title- or credit-only part.
   Look at the posters. More film for an existing series uses the next numbers. If replacing a previously shortened
   edition would change the meaning of existing part numbers, publish a full edition under a new series id and
   retain the old progress unchanged. Write `"replaced_by": "<the new id>"` into the old file, so the same scenes do
   not come twice; its records stay.
4. Edit `app/course_content/stories/my-series.json`:
   - correct what was misheard and where words were split wrongly: read the line, then the frames around it;
   - `zh` and `title`;
   - `tr` of every line, `g` of every word (its short meaning **in this line**) in uz, ru and tj;
   - one to three `ask` per line: a question a learner really has about this line, and its answer;
   - a word the dictionary does not have needs `p` (pinyin) and `m` (meaning) as well;
   - `check`: three to five words of the part, the asked one first, no two with the same short meaning;
   - `end`: the question that makes the next part wanted. The last part of a series needs none.
5. `check my-series all` names what is missing. Repeat until it is silent, then read every line once more.
6. `publish my-series all` uploads the video, its light copy for a slow connection, both once more in small pieces (the web
   page starts from the first of them) and the poster, reads each back from
   `https://media.hskai.app` as a phone does, and saves the file. It needs the environment's network secret for
   `api.cloudflare.com`; without it ask with `request_credential`, never for a key in the chat.
7. `show my-series all` opens the parts. Run `tests/test_story_content.py`, commit, release.

A clip that is a whole story by itself is one part and is never divided or joined with another (the owner, 2027-01-02): up to 180 seconds
and 80 lines. `cut my-clip 1 clip.mp4 --from 0 --to <its end> --whole` and `draft` instead of `split` and `make`, then the same way from step 4.

**Owner direction, 2026-12-27.** Preserve the complete story, exclude post-story closing credits. The agent prepares learning materials and
uploads it. Do not impose editorial filtering, sanitise its language or shorten it on the agent's initiative.
For story songs use the supplied audio and visible lyrics. Clearly label narrative on-screen text as such. Never transcribe credits as a learning line, question or vocabulary item. Never invent dialogue for music, silence or an uncertain recognition.
Texts follow the language rules of `AGENTS.md`: human Uzbek (Latin, o‘ g‘ ’), Russian and Tajik, short, no filler.

## 3. Changing and taking away

- A text: edit the file, `check`, commit. Learners get it after the deploy, at the next opening of Lenta.
- The media: `cut` and `publish` again; the new file gets a new name, so no cache shows the old one.
- Longer parts for a series that is out: `join my-series-2 my-series 1-2 3-4 5-7`. It puts the published neighbouring
  parts together under a new id, keeps every frame, line and translation, and writes `replaced_by` into the old file.
  Correct the words it names, read the `check` of every part, then `check`, `publish` and `show` as above.
- Hide at once: `"hidden": true` on the part or the series. Do this first when somebody complains, then ask.
- The feed orders the series by what people stay with (`design.md` 5a), so no file has a place number. A level with more than
  40 series loses its most boring ones from the feed by itself; nothing is deleted. `"keep": true` on a series holds it there.
- The number of a part and the id of a series never change: learners' progress is kept under them.

## 4. Report

Say what is out (series, parts, seconds, level, share of new words), the full narrative coverage, excluded credit interval and original-file hash, which
words or tones you were not sure about, and where the owner can watch it.
