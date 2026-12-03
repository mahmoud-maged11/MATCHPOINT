# Power BI Phase 4: Release-Pinned Refresh and Runtime Acceptance

## Status

Static preparation is in progress. Power BI Desktop refresh, ClickHouse connectivity, concurrent publication tests, and shared-resource operations remain unapproved and unverified.

The standalone report must read one validated published release for every analytical partition in a complete refresh. The active-release context is the only release selector. A missing, retired, invalid, or incomplete release must fail the refresh; it must not fall back to an unsuffixed view or another release.

## Supported release-pinning design

1. The active-release query validates exactly one non-empty published release and the expected twenty-table Gold completeness marker.
2. The validated row is buffered and is the shared release context for all analytical partitions.
3. Each analytical partition resolves its immutable release-specific table from that shared release identifier.
4. Local date tables remain local and are not treated as Gold release tables.
5. Failed publication leaves the prior active pointer unchanged; the report must retain the last successful refresh state when a subsequent refresh fails.

Static model edits alone do not prove that the Power Query engine evaluates the shared context once for a complete refresh. Runtime acceptance must demonstrate that every partition uses the same release identifier and that no partition independently resolves the active pointer.

## Power BI Desktop acceptance procedure

Use an isolated acceptance copy of the PBIP report and an approved acceptance database. Obtain explicit approval before opening a live connection or refreshing.

1. Record the approved release identifier, publication status, Gold table count, freshness timestamp, and comparison dataset reference using sanitized metadata only.
2. Open the isolated report and verify the release status indicator before refresh.
3. Refresh the complete model once. Record only the release identifier, partition result, refresh status, and sanitized error classification.
4. Verify that every import partition reports the same release identifier and that all twenty required Gold tables are represented.
5. Keep the last valid report copy unchanged until the refresh succeeds. On failure, verify that an invalid, unavailable, or retired release produces a fail-closed error and does not select another release.
6. During an approved isolated publication test, switch the pointer between two retained releases while a refresh is in progress. The refresh must either complete entirely against the pinned release or fail; it must not mix releases.
7. Restore the prior pointer only through the existing publication and rollback procedure. Do not mutate shared databases or active releases for this acceptance.

## Analytical parity matrix

Compare results with the approved Gold dataset for the selected release. Historical counts are reference evidence, not production thresholds.

| Area | Acceptance check |
| --- | --- |
| Canonical count | Total and filtered opportunity counts use distinct opportunity identifiers and are unchanged by category, skill, employment, or work-mode bridge duplication. |
| Filter propagation | Category, skill, employment, and work-mode slicers propagate through the intended bridge path without ambiguous double filtering. |
| Empty and zero state | Empty selections, zero denominators, unknown values, unavailable values, and not-applicable values remain distinct; rate measures are blank when a denominator is unavailable. |
| Salary isolation | Currency and salary period never combine in one benchmark. Disclosure counts, valid midpoint samples, and medians use their defined denominators and exclude undisclosed or invalid midpoint values. |
| Multi-source | Multi-source opportunity counts use the approved source bridge and remain canonical at opportunity grain. |
| Student scope | Student and fresh-graduate results use only warehouse-supported classifications; unsupported scope is shown as unavailable rather than inferred. |
| Release consistency | All analytical partitions use one validated release, including during pointer movement and failed publication. |

## Runtime evidence classification

- Static: TMDL references, relationship definitions, DAX text, report JSON, Markdown structure, and Git diff integrity.
- Runtime required: Power Query evaluation behavior, complete-refresh release uniformity, slicer parity, median and sample-count parity, failure-state preservation, and concurrent publication behavior.
- Not accepted as runtime evidence: a DAX validation measure, hidden fields, summarized export settings, a successful JSON parse, or a keyword scan.

## Remaining dependencies and approvals

- Power BI Desktop or an equivalent supported PBIP refresh runner.
- An isolated acceptance database containing two retained published releases and the twenty-table completeness marker.
- Approved connectivity credentials held outside the repository and never included in diagnostics.
- Approval for Power BI refresh, ClickHouse connectivity, and isolated concurrent-publication testing.
- Backend and frontend workstreams must consume the Phase 2 analytical contract and authorized API fields; no browser-to-ClickHouse access is permitted.

The unresolved sensitive-pattern candidate inventory remains subject to the existing individual contextual review. No candidate is classified as safe from filename, directory, or keyword evidence alone, and no matched source text is emitted.
