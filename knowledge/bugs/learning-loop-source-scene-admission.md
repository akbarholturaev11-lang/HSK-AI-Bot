# Learning Loop: source scenes and mission admission

- Cause: frozen course dialogue filtering can remove intermediate turns, and a
  lesson subtitle may promise content absent from that particular part. Matching
  individual lines or copying the subtitle cannot establish a coherent scene or
  a taught ability. A scene's local answer key also cannot become unseen again
  under a new locale, part or mission ID.
- Fix: the companion compiler requires an agent-reviewed contiguous original
  window with identical Chinese, pinyin and UZ/RU/TJ meanings, learned vocabulary
  and actual mandatory teaching refs. Can-do projections require an admitted
  mission; unknown, missing or changed material falls back explicitly. Compiled
  scene/mission repetitions share a stable exposure ID across parts and locales.
- Risk: structural coverage is not semantic approval. Review only the listed
  source contexts; keep unreviewed contexts unavailable until agent-owned QA.
  Preserve frozen course bytes and the legacy generator entrypoint.
- Prevention: `tests/test_learning_loop_content.py` covers filtered gaps, source
  and locale drift, model/key mismatch, missing teaching, scene-only/zero-slot
  plans, source-bound next questions and exposure identity. The PostgreSQL chain
  tests verify answer disclosure after persistence, existing Admin diagnostics
  and sanitized failure fallback. CI checks generated artifacts for staleness.

## Reviewed meanings and source actors

- Cause: a source-valid translation can still lose a comparison, direction,
  modality, duration or currency unit. Observed examples include ongoing
  three-year employment rendered as completed work, 没有以前好 weakened to
  merely not better, 上来 losing movement toward the speaker, and 买回来
  losing bringing the purchase back. Mixed Latin/Cyrillic words and incorrect
  Russian часы agreement also survived structural source validation. Higher
  levels use named actors, so requiring literal A/B rejects valid scenes.
- Fix: the canonical schema v2 records reviewed locale-only corrections pinned
  to the exact original three-locale map. Admission still matches unchanged
  source names, Chinese, pinyin, translations, scene and contiguous positions;
  only private display maps apply the correction. Presentation alone maps two
  source actors to A/B. Full normalized model echoes are rejected even inside
  longer visible questions. CLI validation errors never print private models.
- Risk: 118 selected windows have agent review, not independent/native
  certification or full legacy-course QA. Gender needs source evidence;
  grammatical gender of котёнок does not establish an animal's sex. Familiar
  姐 does not establish biological sisterhood. Fictional weather, travel,
  prices, schedules and health statements are not live guidance or user facts.
- Prevention: compiler tests cover original-map drift, injected grading/Chinese
  fields, mixed scripts, named actors, same lines in a different scene,
  prefix echoes, and the observed comparison/direction/agreement errors. The
  PostgreSQL chain exercises all three locales through authenticated adapters,
  immutable answers and Admin counts. Already-started locale variants become
  aided after the first committed answer; neither locale nor part renews evidence.

Tajik lexical cross-check for the HSK3 mistaken-identity response used the
Rudaki Institute's [2018 explanatory dictionary, пиндоштан](https://izar.tj/sites/default/files/field/jurnal/farkhangi_tafsirii_zaboni_tochiki_childi_2_dushanbe_-_2018.pdf#page=99).
The dictionary supports the verb meaning; the full sentence remains an
agent-reviewed composition, not a quoted or independently certified translation.

## Known legacy currency-unit defect — excluded, not repaired

HSK2 source lesson 11, block 2, line 1 has `三块五一斤。` (3.5 yuan per jin).
Frozen Uzbek says five fen and Tajik says five fenik: the fractional unit is
wrong; 五 here means five jiao, equivalent to fifty fen. Original Chinese and
pinyin are unambiguous. The Learning Loop ledger deliberately selects the next
comparison pair, leaving this price line out of both scene and mission.

The original course and any associated graded locale tokens remain unchanged.
A separate source-bound legacy migration must reconcile display and graded
consumer fields together before this price task is admitted. Do not mark the
legacy issue fixed by changing only a private display map. The compiler regression
prevents the reviewed fruit window from silently expanding over that line.

## Confirmed mission evidence and first-shown comparisons

- Cause: completion or a replayed shown acknowledgement cannot establish which
  mission was practised. A successful optional insert can also be indistinguishable
  from a swallowed integrity failure unless the durable fact is checked.
- Fix: bind the result to the canonical completion UUID and the receipt's first
  owned shown session; freeze one baseline there. Require current reviewed
  source/model/mode/rubric and a persisted demonstration fact for positive status.
  Include statement/scene in material identity. Keep evidence writes in savepoints
  and result projection after the official commit, with a two-second deadline
  that includes the optional owner-lock wait.
- Risk: a first-shown delta is an observed comparison, not whole-lesson learning
  or causal gain. Private receipt expiry removes current mission detail; dated
  minimal demonstrations remain until account purge. Without an admitted next
  plan the next-part promise remains the title fallback.
- Prevention: receipt/result tests cover session replay, assisted/wrong answers,
  immutable verdicts, source/scope drift, current-band transition, bounded SQL,
  privacy and purge. Real PostgreSQL transport tests reject evidence with a
  temporary CHECK constraint and still preserve the accepted verdict/progress/XP;
  a real competing owner lock also times out without changing the committed
  result. Sanitized failure sites reach the existing Admin Inbox.

## Recognition missions and checkpoint retrieval

A valid private pack can remain unreachable when a checkpoint has no
retention review. The planner accepts an actual graded dialogue recall
before novelty on those checkpoints. Never invent a review or remove a
required card to make room. Preserve the same probe population in both arms.

A failed dialogue review does not certify individual translations or
distractors. Pin the reviewed word, alternatives and localized meaning to
the original lesson. Reject wrong-source, duplicate or ambiguous choices.
The compiler check, private receipt tests and all-level goal/minute matrix
cover admission, answer withholding, reachable exercises and original order.
