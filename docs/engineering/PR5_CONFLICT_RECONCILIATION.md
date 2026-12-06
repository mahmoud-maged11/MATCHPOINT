# PR #5 Selective Conflict Reconciliation

**Reviewed:** 2026-12-06
**Disposition:** retain current MAIN implementations; do not merge PR #5 wholesale.

## Reference identities

- Current GitHub `main`: `b96b4e726342b97cede9386e46c95d9dd6003e4b`.
- PR #5 head (`delivery/phase2`): `389364ad596f08328daa3fd8cea7062085d5c550`.
- Recorded PR base / common ancestor: `0135616cb4dfb9726f9161d91c80d1d5cfe3bd1d` / `bf07e40083da9d3ce38d33b9b08d9807f1d58df3` respectively. GitHub commit comparison confirms current MAIN is 17 commits ahead of the recorded PR base and not behind it. The local `origin/main` ref matches current GitHub MAIN for the three reviewed file blobs.
- PR state at review: open and not mergeable. The local merge base of current MAIN and the PR head is `bf07e40083da9d3ce38d33b9b08d9807f1d58df3`; the graph has 16 MAIN-only and 36 PR-only commits. These counts do not authorize importing the PR history.

## Conflict decisions

### Backend insights repository — retain MAIN

| Reference | Blob |
|---|---|
| MAIN | `e5f82c97011c104d2085755983b002e88fdb3a18` |
| PR #5 | `238cf0062105156e06ccb12936d30666d4dc3302` |

Both sides changed `GetWorkModesAndEmploymentAsync` after the common base. MAIN’s later change is commit `ed3068e13f5ae3cc17a162f41bd5361a7d320fe1`; the PR version is associated with `0617534adc09088428e007e99d9c15ebf24ee004`. In the work-mode and employment-type queries, MAIN groups by the mart bucket and sums the already-aggregated measures. The PR selects the measures directly and omits the grouping.

The Gold marts group by work mode or employment type and use distinct canonical opportunity counts. The existing dbt assertion `assert_gold_no_double_counting_in_marts.sql` checks bridge-grain totals and is present with the same blob on both references. Retain MAIN’s one-row-per-bucket aggregation. It preserves the current backend contract and avoids adopting the older projection. Historical source attribution remains an analytical concern; active collection eligibility belongs in the operational registry and Gold eligibility contracts, not an unreviewed source filter in this repository.

### dbt Dockerfile — retain MAIN for the current Compose initializer

| Reference | Blob |
|---|---|
| MAIN | `b1c22d62195d19042657a4dd40aeea616ded8961` |
| PR #5 | `3a348e82811397ab24bd9a813665d420e9dc1f7e` |

MAIN’s Dockerfile is introduced by `dc43de2747bb4bb4bdaf40de57d9d23ca5bfcb93` and matches the current `warehouse-init` build context and its bootstrap/seed/run command. The PR Dockerfile, associated with `15fb50713a187dc8e70fdf0f1d06b53595e06623`, changes to a `run_dbt.py` entrypoint. As committed, it expects a different build context and does not copy the runner or its direct `matchpoint_process_tree` dependency into the image. PR Compose does not define a dbt image service that would build or mount those files.

Therefore, do not transplant the PR Dockerfile. The PR protected runner may be recovered for an Airflow execution path when that path is integrated with its complete dependency closure and tests. This review does not claim protected-runner parity for the current Compose initializer, nor does it execute warehouse initialization.

### Compose and backend provider — retain MAIN as a coupled unit

| Reference | Blob |
|---|---|
| MAIN | `60e2fa20e26ffcd2953acee175c825dedf7b303f` |
| PR #5 | `becdde7ac6f85be869d22024c8495e04ba77df7` |

MAIN’s Compose topology includes PostgreSQL warehouse, SQL Server application storage, `warehouse-init`, backend, frontend, and ClickHouse. Its backend registers SQL Server for the application database and PostgreSQL for warehouse reads. The PR topology removes SQL Server, the initializer, and frontend; its backend code instead registers PostgreSQL for both separate application and warehouse databases. Both keep OLTP and warehouse roles separate, but their application provider and EF migration contracts differ.

Retain MAIN’s service graph and provider contract. Do not combine PR connection settings with MAIN’s SQL Server backend, and do not remove existing frontend or warehouse initialization services as a textual conflict fix. A provider switch requires a separate migration and startup compatibility decision. Compose has no source registry; it must not be used to re-enable retired collectors.

## Operational and historical scope

These three conflicts do not define the six-active-source/seven-collection-unit registry. Preserve that policy in the approved operational registry and eligibility models. Keep the historical recovery policy and its evidence semantics independent; no source routing, recovery evidence, canonical identity, saved-opportunity, or user-reference data was changed by this reconciliation.

## Validation evidence and limitations

- No source or Compose files were changed in this reconciliation; their current MAIN blobs were retained.
- Existing candidate evidence was reused: Release backend build and 37/37 unit tests passed; dbt parse passed; database-dependent dbt tests remain unverified without an isolated PostgreSQL test database.
- Existing static Compose syntax validation was previously reported as passing. No Docker image was built and no containers or databases were started for this review.
- The backend unit tests do not directly execute the repository SQL. Before changing this query, add a focused test for one canonical opportunity in multiple work-mode and employment-type buckets, verifying one output row per bucket and no Cartesian inflation. Run the existing Gold no-double-counting dbt assertion in an isolated database before accepting mart changes.
- No new tests were run because no executable code changed. No live database or release acceptance is claimed.

## Git disposition

This record is a scoped engineering decision, not a resolution commit on PR #5. PR #5 remains unmerged and unchanged. Any future code integration must be a separate, reviewable change based on current MAIN, preserve the candidate’s six/seven-unit work and historical contracts, and pass the focused tests above. No credentials, environment values, or connection-string values are recorded here.