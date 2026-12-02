# MATCHPOINT — Market Intelligence Power BI Dashboard

## Overview
This directory contains the Git-compatible Power BI Project (.pbip) for the **MATCHPOINT** platform, designed to provide actionable job market, skills, salary, and entry-level career intelligence for job seekers, students, and fresh graduates.

- **Project File:** MATCHPOINT_Market_Intelligence.pbip
- **Report Definition:** MATCHPOINT_Market_Intelligence.Report/
- **Semantic Model:** MATCHPOINT_Market_Intelligence.SemanticModel/
- **Storage Mode:** Import (ClickHouse Analytical Views: w_fct_opportunities and associated dimensions/bridges)

---

## Dashboard Pages (4-Page Architecture)

1. **Market Overview**
   - High-level market demand KPIs (Total Opportunities, Active Opportunities, Active Opportunity Rate, Multi-Source Opportunities, Disclosed Salary Opportunities).
   - Breakdown by job category, opportunity type, posting timeline trends, geographic distribution, and top hiring organizations.

2. **Skills & Career Intelligence**
   - In-demand skills ranking (Top 15 skills by active opportunities) and total unique skills (Total Unique Skills).
   - Skill group distribution (skill_group), experience level breakdown, top 10 highest-paying skills (Median Disclosed Salary, scoped by single currency and salary period), and category-to-skill demand matrix.

3. **Salary & Work Environment**
   - Compensation benchmarks (Median Disclosed Salary, Salary Disclosure Rate).
   - Salary comparisons across job categories and experience levels (guarded against mixing currencies and payment periods).
   - Work mode (Remote, Hybrid, On-site) and employment type distributions across categories.

4. **Students & Fresh Graduates**
   - Dedicated view filtered explicitly to entry-level, fresh graduate, internship, training, and student opportunities (experience_level & opportunity_type).
   - Top entry-level skills, top hiring organizations for juniors, top entry categories, geographic distribution, and upcoming application deadlines.

---

## Core DAX Measures

| Measure | Table | Exact DAX Formula |
| :--- | :--- | :--- |
| Total Opportunities | w_fct_opportunities | COUNTROWS('vw_fct_opportunities') |
| Active Opportunities | w_fct_opportunities | CALCULATE([Total Opportunities], 'vw_fct_opportunities'[is_active] = TRUE()) |
| Active Opportunity Rate | w_fct_opportunities | DIVIDE([Active Opportunities], [Total Opportunities], 0) |
| Multi-Source Opportunities | w_fct_opportunities | CALCULATE([Total Opportunities], 'vw_fct_opportunities'[is_multi_source] = TRUE()) |
| Disclosed Salary Opportunities | w_fct_opportunities | CALCULATE([Total Opportunities], 'vw_fct_opportunities'[has_disclosed_salary] = TRUE()) |
| Salary Disclosure Rate | w_fct_opportunities | DIVIDE([Disclosed Salary Opportunities], [Total Opportunities], 0) |
| Median Disclosed Salary | w_fct_opportunities | IF(HASONEVALUE('vw_fct_opportunities'[currency]) && HASONEVALUE('vw_fct_opportunities'[salary_period]), CALCULATE(MEDIAN('vw_fct_opportunities'[salary_midpoint]), 'vw_fct_opportunities'[has_disclosed_salary] = TRUE()), BLANK()) |
| Active Release Banner | w_fct_opportunities | "Release: " & SELECTEDVALUE('vw_active_release_info'[release_id], "Unknown") |
| Total Unique Skills | w_dim_skills | DISTINCTCOUNT(vw_dim_skills[skill_name]) |

---

## Semantic Model & Relationships
- **Fact & Summary Views:** w_fct_opportunities, w_fct_collection_runs, w_fct_opportunity_sources, w_kpi_executive_summary, w_active_release_info
- **Dimension Views:** w_dim_categories, w_dim_dates_standard, w_dim_locations_active, w_dim_organizations_active, w_dim_skills, w_dim_sources
- **Bridge Views (Many-to-Many):** w_bridge_opportunity_categories, w_bridge_opportunity_employment_types, w_bridge_opportunity_skills, w_bridge_opportunity_work_modes

---

## Data Refresh & Deployment Workflow
1. Ensure the ClickHouse Docker container is running and restored with the target release dataset.
2. Open MATCHPOINT_Market_Intelligence.pbip in **Power BI Desktop**.
3. Click **Refresh** on the Home ribbon to import updated records locally (no On-Premises Data Gateway required).
4. Save (Ctrl + S) to update .Report and .SemanticModel definitions before committing to Git.
5. Publish to **Power BI Service** after security review of exposed model columns prior to embedding.
