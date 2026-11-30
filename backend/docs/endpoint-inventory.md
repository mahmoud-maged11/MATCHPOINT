# Implemented Backend Endpoint Inventory

All routes below are implemented under `/api/v1` and were exercised by the isolated acceptance runner.

- Health: `/health`, `/health/data-freshness`.
- Authentication: `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`.
- User data: `/users/me`, `/users/me/profile`, `/users/me/skills`, and `/users/me/saved` lifecycle routes.
- Taxonomy: `/skills`, `/categories`.
- Opportunities: list, filters, details, sources, match, and skill-gap routes.
- Recommendations: `/recommendations`.
- Insights: overview, skills, organizations, categories, locations, trends, work-modes, and sources.
- Data pulse: overview, sources, and freshness.

Protected routes require a JWT bearer token. Application writes are directed to `app`. Warehouse-backed routes use the read-only warehouse role and do not write to `bronze`, `silver`, or `gold`.
