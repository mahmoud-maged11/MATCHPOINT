# Backend Integration Handover Report — source pulse

On December 11, 2026, the isolated backend returned HTTP 500 for `GET /api/v1/data-pulse/sources`. Running the repository query under the dedicated backend ClickHouse account reproduced exception code 164. The server rejected the query-level change to `join_use_nulls`.

`ClickHouseDataPulseRepository.GetSourcesPulseAsync` now projects `toNullable(argMax(run_status, tuple(started_at, run_id)))` on the right side of the existing left join. This gives an unmatched source a null latest status under the account's default settings. The query preserves an actual empty string, uses the run ID to break timestamp ties, and retains the active-collection filter. The account, grants, API schema, and release selection are unchanged.

Two focused .NET unit tests passed. A read-only ClickHouse fixture verified an unmatched source, a matched empty status, and tied run timestamps. The deployed endpoint returned HTTP 200, four active sources, and the header for release `manual__full_egress_acceptance_f2395e2d2_2e648cd256f56ded`.

The isolated backend image `matchpoint-backend:pulse-cb226df8a96d9619` replaces only the Infrastructure assembly on the previous backend image. The deployment verified an image-only Compose difference and preserved protected container identities. The existing publication evidence covers 20 immutable tables, 151,609 rows, and 15 serving views.

Only `verify_backend_analytical_consumption` and `pipeline_completion` resumed in downstream run `operational__c492efbabb626d7030cb2339745a665ee391e0b3cf79927f238a12f39788b6ef`. Airflow recorded all four task instances and the DAG run as successful. The backend verification XCom matched all eleven configured routes, and the completion XCom reported completed. Collection, dbt and publication did not rerun.
