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
| Active Opportunity Rate | `vw_fct_opportunities` | `DIVIDE([Active Opportunities], [Total Opportunities], 0)` |
| Multi-Source Opportunities | `vw_fct_opportunities` | `CALCULATE([Total Opportunities], 'vw_fct_opportunities'[is_multi_source] = TRUE())` |
| Disclosed Salary Opportunities | `vw_fct_opportunities` | `CALCULATE([Total Opportunities], 'vw_fct_opportunities'[has_disclosed_salary] = TRUE())` |
| Salary Disclosure Rate | `vw_fct_opportunities` | `DIVIDE([Disclosed Salary Opportunities], [Total Opportunities], 0)` |
| Median Disclosed Salary | `vw_fct_opportunities` | `IF(HASONEVALUE('vw_fct_opportunities'[currency]) && HASONEVALUE('vw_fct_opportunities'[salary_period]), CALCULATE(MEDIAN('vw_fct_opportunities'[salary_midpoint]), 'vw_fct_opportunities'[has_disclosed_salary] = TRUE()), BLANK())` |
| Active Release Banner | `vw_fct_opportunities` | `"Release: " & SELECTEDVALUE('vw_active_release_info'[release_id], "Unknown")` |
| Total Unique Skills | `vw_dim_skills` | `DISTINCTCOUNT(vw_dim_skills[skill_name])` |

---

## Semantic Model & Public-Safe Sanitization
- **Fact & Summary Views:** `vw_fct_opportunities`, `vw_fct_collection_runs`, `vw_fct_opportunity_sources`, `vw_kpi_executive_summary`, `vw_active_release_info`
- **Dimension Views:** `vw_dim_categories`, `vw_dim_dates_standard`, `vw_dim_locations_active`, `vw_dim_organizations_active`, `vw_dim_skills`, `vw_dim_sources`
- **Bridge Views (Many-to-Many):** `vw_bridge_opportunity_categories`, `vw_bridge_opportunity_employment_types`, `vw_bridge_opportunity_skills`, `vw_bridge_opportunity_work_modes`
- **Public-Safe Privacy & Copyright Hardening:** Raw scraped text columns (`description`, `requirements`, `source_title`, `source_organization`, `source_location_display`), external direct links (`primary_source_url`, `all_source_urls`, `source_url`, `external_application_url_raw`), internal error logs (`error_message`), and raw observed arrays (`observed_raw_*`) were removed at the Power Query ingestion layer so only aggregated market statistics are retained in the Semantic Model.

---

## KPI Reconciliation (ClickHouse Release `pbi_acceptance_20261130`)
Verified exact parity between `matchpoint_analytics_pbi_acceptance` in ClickHouse and the Power BI Semantic Model after column sanitization and full refresh:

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
1. Ensure the ClickHouse Docker container is running and populated with the target release dataset.
2. Open `MATCHPOINT_Market_Intelligence.pbip` in **Power BI Desktop** (with sequential evaluation configured to prevent local ODBC timeouts).
3. Click **Refresh** on the Home ribbon to import updated records locally (no On-Premises Data Gateway required).
4. Save (`Ctrl + S`) to update `.Report` and `.SemanticModel` definitions before committing to Git.
5. **Publishing Status:** Tenant settings inspection in Power BI Service (`Faculty Of Science` organizational tenant) confirmed that the current standard user license lacks Tenant Administrator privileges (`Tenant settings` / `Embed codes` restricted to admins) and requires a Power BI Pro license or admin enablement for `Publish to web`. No public embed link was generated.
