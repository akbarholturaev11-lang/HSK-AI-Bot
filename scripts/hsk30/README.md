# HSK 3.0 source extraction

This directory contains normalized source material extracted from the HSK 3.0 course books before runtime integration.

Current source:
- `HSK 3.0 PDF/新HSK教程1.pdf`
- N1 course outline: `nhsk1_course_outline.json`
- First verified lesson seed: `seed_nhsk1_lesson_01.py`

Rules:
- Keep the textbook Chinese dialogue and pinyin exactly as the source.
- Add UZ/RU/TJ as a separate translation layer.
- Keep proper nouns separate from the 300-word syllabus vocabulary count.
- Do not copy textbook exercise pages into runtime data; Course V3 will generate interactive exercises from vocabulary + grammar + dialogue.
- Record PDF/printed page provenance for every extracted lesson.


## N1 source audit

- `nhsk1_vocab_index.json` is a direct audit layer for the book's end-of-book vocabulary index (PDF pages 136-142).
- The common vocabulary index contains 307 rows. Eight are explicitly marked by the book as beyond the syllabus: 病人, 服务员, 机场, 接, 斤, 售货员, 药, 医.
- The proper-noun index contains 12 rows. Four recurring character names used in lesson dialogues are retained separately as allowed extras: 安妮, 白家月, 陈天中, 李文.
- The book also states that the course is aligned to 300 words. Because that publisher claim does not map transparently to the raw index row counts, the extraction preserves both facts rather than silently forcing the index to 300.
- `verify_nhsk1_source.py` checks exact common-word coverage, source proper nouns, allowed character-name extras, 15 lessons, 45 dialogue blocks, 203 dialogue lines, and 40 grammar points.


## Build normalized N1 bundle

Run:

```bash
python scripts/hsk30/verify_nhsk1_lesson_01.py
python scripts/hsk30/verify_nhsk1_source.py
python scripts/hsk30/build_nhsk1_source_bundle.py
```

The builder emits:

- `scripts/hsk30/generated/nhsk1/manifest.json`
- `scripts/hsk30/generated/nhsk1/wordlist.json`
- `scripts/hsk30/generated/nhsk1/grammar.json`
- `scripts/hsk30/generated/nhsk1/dialogues.json`
- `scripts/hsk30/generated/nhsk1/proper_nouns.json`

The generated bundle is derived only from the verified lesson seeds and the book-end vocabulary index audit.


## N2 extraction

Canonical source record (the local Git LFS object was checksum-verified on
2026-10-15):

- path: `HSK 3.0 PDF/新HSK2 教材.pdf`
- SHA-256: `12a7ca82d9ede40e7bcdad36b4198e20db311d378d407b1f80dcc9b26b48f003`
- size: `52681582` bytes
- pages: 164 scanned pages
- printed-page offset: PDF page = printed page + 16 for lesson content

Current local extraction snapshot (2026-10-15): all 15 source-lesson seed files
exist, and `python scripts/hsk30/verify_nhsk2_source.py` passes their structural,
count and vocabulary-index checks. The source index has 207 rows, 206 unique
spellings, 10 beyond-syllabus rows and 3 proper nouns. The runtime directory
currently contains 73 mini-lesson JSON files. These checks do not independently
prove every dialogue line against the rendered PDF pages or establish a live
production rollout.

To rebuild and verify the normalized bundle after a source change:

```bash
python scripts/hsk30/verify_nhsk2_source.py
python scripts/hsk30/build_nhsk2_source_bundle.py
```

After changing the text of a grammar example (pinyin, UZ, RU or TJ), also rebuild
the lessons and everything pinned to their bytes:

```bash
python scripts/gen_course_v3_from_seed.py --track hsk30 --level nhsk2
python scripts/course_nhsk2_example_review.py --write
# set source_sha of the changed nhsk2 parts in localization/lessons/learning_loop_words.json
python scripts/course_learning_loop_content.py --write
```

`course_nhsk2_example_review.py` refuses a rebuild that changes anything besides
example text, because learners' saved progress points at lesson ids, card
positions and answers.
