# Learning Loop probe report: repeated SQL extraction

- **Sabab:** the full analytics candidate run reached the existing 10-second
  PostgreSQL statement timeout for 5,001 synthetic probe units / 10,002 facts.
  The expanded SQL repeated identical regex extractions across validation,
  aggregates and response-window conditions; the single-use CTE did not fence
  that work. The rest of the run passed 699 tests and 1,948 subtests, with
  37 separate environment guards skipped. That run was not a full pass.
- **Fix:** filter canonical owner/source/stage/server-time candidates first,
  then parse each closed field once in a PostgreSQL `MATERIALIZED` evidence CTE.
  Unit summaries and unknown coverage share it in one statement/snapshot.
  A coverage-driven outer join preserves the unknown count even with no valid
  units. SQLite keeps its existing safe JSON field validation.
- **Risk:** temporary CTE storage scales with the complete matching history
  for the existing bounded owner page. No row cutoff, larger timeout, retry,
  new index/table or narrower outcome denominator is introduced. Meaning,
  source/owner guards and exact recall boundaries are unchanged.
- **Prevention:** retain the >5,000-unit PostgreSQL test with its unchanged
  `statement_timeout=10000`, plus exact microsecond boundaries, corrupt-only
  coverage and empty evidence. Added SQLite/PostgreSQL cases exclude unrelated
  owners, sources, purposes, stages, pre-enrollment and future records.
  The focused probe/outcome modules pass 20 tests after the change.

Analytics Impact: same read-only units, counts, unknowns and missing bounds;
no new event or learner result writer. Monitoring Impact: same Admin read
failure path and existing lessons mapping; no new intake or incident category.
