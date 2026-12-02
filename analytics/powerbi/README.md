# MATCHPOINT — Market Intelligence Power BI Dashboard

## Overview
This directory contains the Git-compatible Power BI Project (.pbip) for the **MATCHPOINT** platform, designed to provide actionable job market, skills, salary, and entry-level career intelligence for job seekers, students, and fresh graduates.

- **Project File:** MATCHPOINT_Market_Intelligence.pbip
- **Report Definition:** MATCHPOINT_Market_Intelligence.Report/
- **Semantic Model:** MATCHPOINT_Market_Intelligence.SemanticModel/
- **Data Source:** ClickHouse Analytical Views (w_fct_opportunities and associated dimensions/bridges)

---

## Dashboard Pages (4-Page Architecture)

1. **Market Overview**
   - High-level market demand KPIs (Total Opportunities, Active Opportunities, Active Opportunity Rate, Hiring Organizations, Disclosed Salary Opportunities).
   - Breakdown by job category, opportunity type, posting timeline trends, geographic distribution, and top hiring organizations.

2. **Skills & Career Intelligence**
   - In-demand skills ranking (Top 15 skills by active opportunities).
   - Skill group distribution (skill_group), experience level breakdown, top 10 highest-paying skills (Median Disclosed Salary), and category-to-skill demand matrix.

3. **Salary & Work Environment**
   - Compensation benchmarks (Median Disclosed Salary, Salary Disclosure Rate).
   - Salary comparisons across job categories and experience levels.
   - Work mode (Remote, Hybrid, On-site) and employment type distributions across categories.

4. **Students & Fresh Graduates**
   - Dedicated view filtered explicitly to entry-level, fresh graduate, internship, training, and student opportunities (experience_level & opportunity_type).
   - Top entry-level skills, top hiring organizations for juniors, top entry categories, geographic distribution, and upcoming application deadlines.

---

## Core DAX Measures

| Measure | Table | Formula / Logic |
| :--- | :--- | :--- |
| Total Opportunities | w_fct_opportunities | COUNTROWS(vw_fct_opportunities) |
| Active Opportunities | w_fct_opportunities | CALCULATE(COUNTROWS(vw_fct_opportunities), vw_fct_opportunities[is_active] = 1) |
| Active Opportunity Rate | w_fct_opportunities | DIVIDE([Active Opportunities], [Total Opportunities], 0) |
| Disclosed Salary Opportunities | w_fct_opportunities | CALCULATE([Active Opportunities], NOT(ISBLANK(vw_fct_opportunities[salary_mid]))) |
| Salary Disclosure Rate | w_fct_opportunities | DIVIDE([Disclosed Salary Opportunities], [Active Opportunities], 0) |
| Median Disclosed Salary | w_fct_opportunities | MEDIAN(vw_fct_opportunities[salary_mid]) |
| Total Unique Skills | w_dim_skills | DISTINCTCOUNT(vw_dim_skills[skill_name]) |

---

## Semantic Model & Relationships
- **Fact Table:** w_fct_opportunities
- **Dimension Tables:** w_dim_categories, w_dim_skills, w_dim_organizations_active, w_dim_locations_active, w_dim_sources
- **Bridge Tables (Many-to-Many):** w_bridge_opportunity_skills, w_bridge_opportunity_categories, w_bridge_opportunity_work_modes, w_bridge_opportunity_employment_types (configured with bi-directional cross-filtering where needed for cross-dimension matrix visuals).

---

## Data Refresh & Maintenance Workflow
1. Ensure the ClickHouse Docker container is running and updated with the latest dataset backup.
2. Open MATCHPOINT_Market_Intelligence.pbip in **Power BI Desktop**.
3. Click **Refresh** on the Home ribbon to pull updated records from ClickHouse.
4. Save (Ctrl + S) to update the .Report and .SemanticModel definitions before committing to Git.
