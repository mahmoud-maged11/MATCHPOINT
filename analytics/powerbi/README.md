# MATCHPOINT — Market Intelligence Power BI Dashboard

## Overview
This directory contains the Git-compatible Power BI Project (`.pbip`) for the **MATCHPOINT** platform, designed to provide actionable job market, skills, salary, and entry-level career intelligence for job seekers, students, and fresh graduates.

- **Project File:** `MATCHPOINT_Market_Intelligence.pbip`
- **Report Definition:** `MATCHPOINT_Market_Intelligence.Report/`
- **Semantic Model:** `MATCHPOINT_Market_Intelligence.SemanticModel/`
- **Storage Mode:** Import (ClickHouse Analytical Views: `vw_fct_opportunities` and associated dimensions/bridges)

---

## Dashboard Pages (4-Page Architecture)

1. **Market Overview**
   - High-level market demand KPIs (`Total Opportunities`, `Active Opportunities`, `Active Opportunity Rate`, `Multi-Source Opportunities`, `Disclosed Salary Opportunities`).
   - Breakdown by job category, opportunity type, posting timeline trends, geographic distribution, and top hiring organizations.

2. **Skills & Career Intelligence**
   - In-demand skills ranking (Top 15 skills by active opportunities) and total unique skills (`Total Unique Skills`).
   - Skill group distribution (`skill_group`), experience level breakdown, top 10 highest-paying skills (`Median Disclosed Salary`, scoped by single currency and salary period), and category-to-skill demand matrix.
   - Currency and payment-period slicers are isolated to salary visuals only so non-salary charts remain unbiased across all opportunities.

3. **Salary & Work Environment**
   - Compensation benchmarks (`Median Disclosed Salary`, `Salary Disclosure Rate`).
   - Salary comparisons across job categories and experience levels (guarded against mixing currencies and payment periods).
   - Work mode (Remote, Hybrid, On-site) and employment type distributions across categories.

4. **Students & Fresh Graduates**
   - Dedicated view filtered explicitly to entry-level, fresh graduate, internship, training, and student opportunities (`experience_level` & `opportunity_type`).
   - Top entry-level skills, top hiring organizations for juniors, top entry categories, geographic distribution, and upcoming application deadlines.

---

## Core DAX Measures

| Measure | Table | Exact DAX Formula |
| :--- | :--- | :--- |
| Total Opportunities | `vw_fct_opportunities` | `COUNTROWS('vw_fct_opportunities')` |
| Active Opportunities | `vw_fct_opportunities` | `CALCULATE([Total Opportunities], 'vw_fct_opportunities'[is_active] = TRUE())` |
| Active Opportunity Rate | `vw_fct_opportunities` | `DIVIDE([Active Opportunities], [Total Opportunities])`; blank when the canonical denominator is zero or unavailable |
| Multi-Source Opportunities | `vw_fct_opportunities` | `CALCULATE([Total Opportunities], 'vw_fct_opportunities'[is_multi_source] = TRUE())` |
| Disclosed Salary Opportunities | `vw_fct_opportunities` | `CALCULATE([Total Opportunities], 'vw_fct_opportunities'[has_disclosed_salary] = TRUE())` |
| Salary Disclosure Rate | `vw_fct_opportunities` | `DIVIDE([Disclosed Salary Opportunities], [Total Opportunities])`; blank when the canonical denominator is zero or unavailable |
| Median Disclosed Salary | `vw_fct_opportunities` | `IF(HASONEVALUE('vw_fct_opportunities'[currency]) && HASONEVALUE('vw_fct_opportunities'[salary_period]), CALCULATE(MEDIAN('vw_fct_opportunities'[salary_midpoint]), 'vw_fct_opportunities'[has_disclosed_salary] = TRUE()), BLANK())` |
| Active Release Banner | `vw_fct_opportunities` | `"Release: " & SELECTEDVALUE('vw_active_release_info'[release_id], "Unknown")` |
| Total Unique Skills | `vw_dim_skills` | `DISTINCTCOUNT(vw_dim_skills[skill_name])` |
| Salary Midpoint Sample Count | `vw_fct_opportunities` | `DISTINCTCOUNT(opportunity_id)` where `has_disclosed_salary = TRUE()` and `salary_midpoint` is non-null |
| Salary Midpoint Data State | `vw_fct_opportunities` | Requires one currency and salary period; returns an explicit selection, unavailable-sample, or available state |
| Active Release Validation Status | `vw_active_release_info` | Requires exactly one published release row with `table_count = 20` |

---

## Semantic Model & Public-Safe Sanitization
- **Fact & Summary Views:** `vw_fct_opportunities`, `vw_fct_collection_runs`, `vw_fct_opportunity_sources`, `vw_kpi_executive_summary`, `vw_active_release_info`
- **Dimension Views:** `vw_dim_categories`, `vw_dim_dates_standard`, `vw_dim_locations_active`, `vw_dim_organizations_active`, `vw_dim_skills`, `vw_dim_sources`
- **Bridge Views (Many-to-Many):** `vw_bridge_opportunity_categories`, `vw_bridge_opportunity_employment_types`, `vw_bridge_opportunity_skills`, `vw_bridge_opportunity_work_modes`
- **Privacy & Copyright Hardening:** Raw scraped text columns (`description`, `requirements`, `source_title`, `source_organization`, `source_location_display`), external direct links (`primary_source_url`, `all_source_urls`, `source_url`, `external_application_url_raw`), internal error logs (`error_message`), and raw observed arrays (`observed_raw_*`) were removed at the Power Query ingestion layer.
- **Security boundary clarification:** The retained model still includes row-level identifiers, titles, organization/location fields, eligibility, salary/status fields, source identity, and association keys. Summarized export settings and hidden fields do not establish an aggregate-only security boundary. This PBIP is a standalone analytical deliverable; the public website must use authorized backend aggregates and must not depend on Power BI licensing, embedding, or authentication.

## Multi-Source KPI Reconciliation

The model contains the `Multi-Source Opportunities` measure, calculated from the canonical opportunity fact using `is_multi_source = TRUE()`. The tracked visual inventory is authoritative for placement; this document does not imply that a visible Market Overview card exists unless the inventory proves it. Any future placement must use the canonical fact and must not count bridge or source-listing rows. The accepted reference value is 38 for the documented acceptance population and remains subject to runtime parity validation.

The standalone report now includes a Market Overview card for this measure using the existing KPI-card styling. Its static placement is verified in the tracked visual definition; runtime visual rendering and value parity remain open.

## Relationship and canonical-grain remediation

`Total Opportunities` now uses `DISTINCTCOUNT(opportunity_id)` so canonical KPIs remain protected if a bridge filter reaches the fact table. The salary midpoint sample count and median apply the same canonical key and exclude null midpoints.

The four auto-detected bridge relationships remain bidirectional in the PBIP definition. A static direction change cannot be accepted without Power BI Desktop validation of category, skill, employment, and work-mode slicers. This remains an explicit runtime blocker; no claim is made that the current relationship graph is ambiguity-free.

---

## KPI Reconciliation (Historical Reference Evidence)
The values below are historical parity evidence from the documented `pbi_acceptance_20261130` acceptance population. They are not a current-release guarantee or a hardcoded production threshold. The latest accepted downstream checkpoint uses the release `final_20261130_pointer`; runtime Power BI connectivity was not exercised there.

| KPI Metric | ClickHouse Certified Value |
| :--- | :--- |
| Active Release ID | `pbi_acceptance_20261130` |
| Total Opportunities | `22,164` |
| Active Opportunities | `12,868` |
| Active Opportunity Rate | `58.06%` |
| Multi-Source Opportunities | `38` |
| Disclosed Salary Opportunities | `2,019` |
| Salary Disclosure Rate | `9.11%` |

---

## Data Refresh & Publishing Governance
1. Resolve the ClickHouse active release once and validate `status=published` and `table_count=20` before refresh.
2. Bind the complete refresh to that one release identifier; do not combine unsuffixed or cross-release tables.
3. Open `MATCHPOINT_Market_Intelligence.pbip` in **Power BI Desktop** (with sequential evaluation configured to prevent local ODBC timeouts).
4. Click **Refresh** on the Home ribbon to import the validated release locally (no On-Premises Data Gateway is required for the documented local workflow).
5. Save (`Ctrl + S`) to update `.Report` and `.SemanticModel` definitions only when an approved standalone Power BI change is intended.
6. **Publishing Status:** Public publication remains disabled. No public embed link is generated, and the website has no Power BI licensing, embedding, or authentication dependency.

## Final Delivery Configuration (`WS08_P00`)
- **Connection Parameters** (in `MATCHPOINT_Market_Intelligence.SemanticModel/definition/expressions.tmdl`):
  - `pOdbcDsn`: `"MATCHPOINT_ClickHouse_ReadOnly"`
  - `pClickHouseDatabase`: `"mp_airflow_v3_4a0fb968caaf"`
  - `pExpectedReleaseId`: `"manual__full_egress_acceptance_f2395e2d2_2e648cd256f56ded"`
- **Report Scope**: 2 pages (`Market Overview` and `Students & Fresh Graduates`).
- **Engineering Delivery Notes**: See `docs/engineering/WS08_P00_POWERBI_FINAL_DELIVERY.md`.
