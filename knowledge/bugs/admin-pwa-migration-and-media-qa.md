# Admin PWA migration and media QA boundaries

- Cause: a migration rehearsal had its own literal 0130 upper bound after the
  standalone initializer deferred the new 0131 table. Local model-created
  fixtures concealed the missing real migration. CI also ran real video tests
  before installing ffprobe/FFmpeg.
- Fix: the disposable PostgreSQL rehearsal derives its reviewed boundary from
  `scripts.qa_standalone_bootstrap.EXPECTED_HEAD`, runs each real 0103..head
  migration and verifies deferred table/column parity. CI installs FFmpeg
  before unit and browser media tests.
- Risk: this is the isolated empty-QA migration path, not permission to run
  historical cold-start migrations or a schema initializer on a populated DB.
  A missing production encoder still fails closed with unavailable.
- Prevention: update the explicit initializer head/deferred models and real
  Alembic migration together. Keep true video decoding/encoding tests; do not
  replace them with mocks or skip them to conceal absent CI dependencies.

Later Smart migrations reproduced this boundary error: the initializer still
pinned 0161 and precreated `smart_reminder_analysis_checkpoints` while its
`smart_reminder_jobs` parent was deferred. Review 0162/0163 together, defer the
checkpoint table to its real migration, and pin 0163. The static FK-closure test
now rejects any initial table referencing a deferred parent, alongside the real
0103-through-head PostgreSQL rehearsal. Empty-QA verification must accept only
0150's exact inert rollout singleton `(1, 0, 0, waiting)` while continuing to
reject all learner rows and changed/missing control state. This changes neither
the fixed Railway binding nor the empty-target approval guard; no initializer
was run on Railway or a populated database for this repair.

The revoke browser regression must settle the fresh online login and its
independent private bootstrap reads before revoking that session. Otherwise
a correctly denied outstanding read can remove the navigation element before
the test's intended protected navigation. Await fresh authentication and
network idle; keep the actual post-revoke UI read/401 assertion. Do not weaken
server revocation or silently swallow a missing-button timeout.

The separate historical CI smoke intentionally upgrades only 0110–0132, so its
column equality cannot directly use later ORM columns: `diagnostic_kind` belongs
to 0156 and native report `submitted_platform` to 0165. Keep those exact later
columns outside the 0132 expectation, without skipping the remaining equality
or rollback/re-upgrade. The current-head 0103-through-reviewed-head PostgreSQL
rehearsal must still require complete ORM column parity, including both fields.
The actual 0132 workflow assertion and 0120 rollback/0132 re-upgrade were replayed
in an owned UUID schema alongside that current-head regression; no production
schema or migration was changed.

A legacy active discount with notifications enabled must hydrate its current
On option before allowing the permitted Off change. Omitting the current
option silently selected Off as the initial baseline, making dirty-state Save
unreachable. Preserve current state; test Off -> On reversion disables Save,
then sign the actual Off mutation. Activation of legacy notices stays denied.

The campaign preview browser regression decodes actual H.264 MP4 metadata.
Linux CI uses the explicitly installed branded Chrome channel for this
media test (`ADMIN_PWA_MEDIA_BROWSER_CHANNEL=chrome`), while other fixtures
retain Chromium. Keep the actual videoWidth/decode assertion rather than
weakening it to a visible element; branded-browser media codec support is
documented at https://playwright.dev/python/docs/browsers .


## PostgreSQL aggregate expressions

SQLite accepts separately constructed equivalent CASE expressions in SELECT and
GROUP BY. PostgreSQL sees their different bind parameters as different expressions
and refuses the aggregate. Reuse the same SQLAlchemy expression object, and run
new analytics projections against the real isolated PostgreSQL fixture. The
analytics suite covers the complete section set and canonical/currency/cohort
regressions; SQLite alone is insufficient evidence.


## Exact analytics routes in browser bridges

The standalone section endpoint and course HSK 3.0 endpoint both end in
`/analytics`, but have different strict payloads. A suffix-based UI fixture
intercepted `hsk30/analytics` and read a nonexistent section, stopping the combined
Linux suite. Match `/api/admin/v1/analytics` exactly and retain the separate
course bridge. The combined minimal-Inbox/course browser is the regression.
