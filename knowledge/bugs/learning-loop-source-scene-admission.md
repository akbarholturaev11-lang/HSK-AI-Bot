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
