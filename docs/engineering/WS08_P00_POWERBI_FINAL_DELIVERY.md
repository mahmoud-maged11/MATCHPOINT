# WS08 P00 ? Power BI Final Delivery (`MATCHPOINT_Market_Intelligence`)

## 1. Scope & Delivery Summary
- **Project**: `analytics/powerbi/MATCHPOINT_Market_Intelligence.pbip` (PBIP / TMDL / PBIR format)
- **Active Pages (2)**:
  1. `Market Overview` (`cd31fcb7e6eba3b3265b`)
  2. `Students & Fresh Graduates` (`e079364bc893b8aae811`)
- **Retired Pages Removed (2)**: `Skills & Career intelligence` (`4609d9f6a1a0060a2d31`) and `Salary & Work Env.` (`2814520cec8caafdfafa`).

## 2. Parameterized ClickHouse Connection & Release Validation
- **`pOdbcDsn`** (default: `"MATCHPOINT_ClickHouse_ReadOnly"`): Parameterizes ODBC DSN across all 15 import partitions.
- **`pClickHouseDatabase`** (default: `"mp_airflow_v3_4a0fb968caaf"`): Parameterizes target ClickHouse database without hardcoded acceptance names.
- **`pExpectedReleaseId`** (default: `"manual__full_egress_acceptance_f2395e2d2_2e648cd256f56ded"`): Enforces release consistency in `vw_active_release_info` alongside `status = "published"`, `table_count = 20`, and `coverage_status = "complete"`.

## 3. Serving Contract Alignment & Schema Fixes
- **Removed 21 obsolete column drops**: Stripped 7 `Table.RemoveColumns` steps referencing columns already absent from `analytics/powerbi/contracts/powerbi_views.json`.
- **Added 9 missing TMDL columns**:
  - `vw_fct_opportunities`: `is_operationally_eligible`, `is_analytics_eligible`, `deadline_calendar_date`
  - `vw_active_release_info`: `coverage_status`
  - `vw_kpi_executive_summary`: `historical_only_active_opportunities`
  - `vw_dim_sources`: `is_active_collection`, `is_current_opportunity_eligible`, `is_analytics_eligible`, `active_collection_unit_count`
- **Safe Numeric Casting**: Applied `Number.From(..., "en-US")` and `Int64.From(..., "en-US")` in `vw_kpi_executive_summary` to prevent unsigned integer overflow or type mismatches.

## 4. Semantic Model DAX & Report Visual Fixes
- **Eligibility Rules**:
  - `Total Opportunities` filters `is_analytics_eligible = TRUE()`.
  - `Active Opportunities` enforces `is_analytics_eligible = TRUE() && is_active = TRUE() && is_operationally_eligible = TRUE()`.
  - Added `Historical-Only Active Opportunities` (`is_active = TRUE() && is_operationally_eligible = FALSE()`).
- **Students & Fresh Graduates Scope**: Applied page-level filter (`is_analytics_eligible = TRUE()` and `experience_level = "entry_level" || opportunity_type IN {"internship", "training", "graduate_program"}`), fixed the 3 Top-12 visual filters (Categories, Organizations, Governorates) to rank by their displayed entities instead of `skill_name`, aligned the Work Mode slicer to `vw_bridge_opportunity_work_modes[work_mode]`, and updated the KPI card to `Early-Career Opportunities`.
- **Brand Theme**: Applied MATCHPOINT brand palette (`#6554C0`, `#7164D2`, `#20213B`, `#F7F8FC`, `#172033`) aligned with `frontend/src/styles.css`.

## 5. Verification & Power BI Desktop Check
- Static validation passed for all 54 JSON report/theme files and all TMDL semantic model definitions (0 hardcoded acceptance DSNs, 0 obsolete `Table.RemoveColumns` steps, 0 broken page references).
- **Next step for maintainer**: Open `analytics/powerbi/MATCHPOINT_Market_Intelligence.pbip` in Power BI Desktop, verify parameters (`pOdbcDsn`, `pClickHouseDatabase`, `pExpectedReleaseId`), click **Refresh**, and confirm all visuals populate cleanly.
