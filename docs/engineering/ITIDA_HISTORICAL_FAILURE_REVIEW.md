# ITIDA historical failure and partial-persistence review

## Sources inspected

The historical `fix/ws04-p01-egyincs-resilience` worktree was inspected read-only
at `75eb6a4`, based on `1d69196`. The relevant provenance includes PR #16's
ITIDA discovery coverage, PR #17's sanitized Bronze rejection persistence
(`f7047c1`), and PR #38's ITIDA category and rejection diagnostics
(`cae8dd7`, merged by `fa1d4c8`). PR #38's engineering note records the
historical run `fa28fb9d-e89d-47bf-8224-4f6bf8cd35f9`: 527 received, 34 invalid,
32 persisted slug identities, and two rejections without stored identities.
The original rejection reasons were unavailable after sanitization. The
separate historical Bronze snapshot reported 522 ITIDA listings and zero
duplicate identities; the latest completed ITIDA run at that review was dated
November 28.

These figures are preserved as historical evidence. No source request or
database operation was performed during this review.

## Confirmed exception path

The historical and current collector both accumulate program and event results
in local lists and concatenate them only after both traversals succeed. A later
program/event detail or pagination exception therefore escapes before
`BaseScraper.run()` returns its result. The CLI's normal Bronze persistence call
is after that return, so previously accepted in-memory records are not handed
to persistence on this exception path. This is a confirmed loss hazard in the
implementation, but the sanitized historical record does not establish that
this was the cause of run `fa28fb9d` or of any later live failure.

## Scoped correction

The current integration branch now records each accepted program/event in a
per-run accumulator. If a later traversal stage fails after at least one record
was accepted, the collector returns those rows with `source_error`. The CLI
persists them as a `partial` run through the existing transactional Bronze
writer. Airflow's runner and gate continue to reject the partial status, so it
cannot trigger dbt or downstream publication. If a failure occurs before any
record is collected, the original exception path remains in place. Diagnostics
emit only the allowlisted stage and exception type; raw messages remain
suppressed.

Focused fixtures cover early exceptions, a later event-detail exception after
both a program and an event were collected, partial persistence, and gate
closure. A dedicated local command triggers only ITIDA for full-path validation.
