# MATCHPOINT Backend — Frontend API Contract

**Base URL:** `/api/v1`  
**JSON Naming:** `snake_case`  
**Dates:** ISO-8601 UTC (`2026-11-29T07:00:00Z`)  
**Nulls:** Explicitly serialized as `null` (never omitted).

---

## 1. Standard Response Envelope

All endpoints return:

```json
{
  "success": true,
  "data": {},
  "error": null,
  "meta": { "timestamp": "2026-11-29T07:00:00Z" }
}
```

### Error Envelope

```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "One or more validation errors occurred.",
    "details": { "field": ["Error message"] }
  },
  "meta": { "timestamp": "2026-11-29T07:00:00Z" }
}
```

Common error codes: `VALIDATION_ERROR` (`400`), `UNAUTHORIZED` / `INVALID_CREDENTIALS` / `TOKEN_EXPIRED` / `TOKEN_REVOKED` (`401`), `FORBIDDEN` (`403`), `OPPORTUNITY_NOT_FOUND` / `SAVED_OPPORTUNITY_NOT_FOUND` (`404`), `EMAIL_ALREADY_EXISTS` / `SKILL_ALREADY_EXISTS` (`409`), `429` on auth rate limit.

---

## 2. Pagination Format

```json
{
  "items": [],
  "total": 0,
  "page": 1,
  "page_size": 20,
  "has_next_page": false
}
```

- Default `page = 1`, `page_size = 20` (max `50`).
- Empty lists return `200 OK` with `items: []`, `total: 0`.

---

## 3. Null & Array Semantics (Data Contract v3.0.0)

- `work_modes`, `employment_types`, `categories`, `required_skills`:
  - `null` → not provided by the source (show "Not specified").
  - `[]` → explicitly confirmed empty by the source.
- `applicant_eligibility_raw`: Always display directly; never assume `is_online_location_label = true` guarantees Egyptian applicant eligibility.

---

## 4. Authentication

- Send `Authorization: Bearer <access_token>` on protected endpoints.
- Access tokens expire in `30` minutes (`ACCESS_TOKEN_EXPIRE_MINUTES`).
- Rotate tokens via `POST /api/v1/auth/refresh` with `{ "refresh_token": "..." }`.
- Reusing a rotated/revoked refresh token invalidates all active sessions for that user.

---

## 5. Recommendation Score Semantics

- `overall_score` (`0.0` to `1.0` or `null`): Represents **profile compatibility**, not hiring probability.
- Factors (`skills` 45%, `career_interest` 20%, `experience` 15%, `location` 10%, `work_mode` 10%):
  - Factors with missing data (`is_evaluated: false`) are excluded from `applied_weight_total` and listed in `unknown_information` rather than penalized.
- New users with empty profiles receive `is_personalized: false` with a `fallback_reason` and recent active opportunities.

---

## 6. Endpoint Summary

See [requests.http](../requests.http) and `/swagger` for full request/response examples across all endpoints:
- **Health:** `GET /health`, `GET /health/data-freshness`
- **Auth:** `POST /api/v1/auth/{register,login,refresh,logout}`
- **Users & Profile:** `GET /api/v1/users/me`, `GET|PATCH /api/v1/users/me/profile`, `GET|POST /api/v1/users/me/skills`, `DELETE /api/v1/users/me/skills/{skillKey}`
- **Taxonomy:** `GET /api/v1/skills`, `GET /api/v1/categories`
- **Opportunities:** `GET /api/v1/opportunities`, `GET /api/v1/opportunities/filters`, `GET /api/v1/opportunities/{id}`, `GET /api/v1/opportunities/{id}/sources`
- **Recommendations:** `GET /api/v1/recommendations`, `GET /api/v1/opportunities/{id}/match`, `GET /api/v1/opportunities/{id}/skill-gap`
- **Learning:** `GET /api/v1/learning`, `GET /api/v1/learning/{id}`, `GET /api/v1/learning/{id}/sources`
- **Saved:** `GET /api/v1/users/me/saved`, `GET|PUT|DELETE /api/v1/users/me/saved/{id}`
- **Insights:** `GET /api/v1/insights/{overview,skills,organizations,categories,locations,trends,work-modes,sources}`
- **Data Pulse:** `GET /api/v1/data-pulse`, `GET /api/v1/data-pulse/{sources,freshness}`

### Learning Endpoints

All Learning endpoints require `Authorization: Bearer <access_token>` (`401` when missing or invalid) and restrict results to Gold warehouse records where `opportunity_type = "training"` and `is_operationally_eligible = TRUE`.

- **`GET /api/v1/learning`**
  - **Query parameters:** `q` (optional search string), `category` (repeatable category key), `source` (repeatable source name), `work_mode` (repeatable work mode), `page` (default `1`, min `1`), `page_size` (default `20`, range `1..50`), `sort` (`newest` default, `relevance`, `recently_collected`).
  - **Response (`200 OK`):** `ApiResponse<PagedResult<OpportunitySummaryDto>>`. Empty results return `200 OK` with `items: []`, `total: 0`, `has_next_page: false`.
  - **Nullability:** `work_modes`, `employment_types`, `categories`, `required_skills`, `applicant_eligibility_raw`, `dates.deadline`, `dates.deadline_raw`, `dates.deadline_precision`, and `salary.*` are explicitly serialized as `null` when not provided by the source.
- **`GET /api/v1/learning/{id}`**
  - **Response (`200 OK`):** `ApiResponse<OpportunityDetailDto>` when the record exists and `opportunity_type = "training"`.
  - **Error (`404 Not Found`):** `error.code = "LEARNING_OPPORTUNITY_NOT_FOUND"` when `{id}` does not exist or belongs to a non-training opportunity.
- **`GET /api/v1/learning/{id}/sources`**
  - **Response (`200 OK`):** `ApiResponse<OpportunitySourceDetailDto[]>` listing source enrollment URLs when the record exists and `opportunity_type = "training"`.
  - **Error (`404 Not Found`):** `error.code = "LEARNING_OPPORTUNITY_NOT_FOUND"` when `{id}` does not exist or belongs to a non-training opportunity.
