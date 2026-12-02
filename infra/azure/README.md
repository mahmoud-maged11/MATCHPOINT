# Azure VM deployment preparation

This directory contains reviewable, non-provisioning preparation for the
agreed architecture: one Azure Ubuntu VM running the existing MATCHPOINT
Docker Compose stack. It does not replace the existing Compose file,
PostgreSQL databases, ClickHouse container, API contracts, or Data Contract
v3.0.0.

The deployment target is the already implemented backend and its existing
database/container topology. Airflow, Power BI, and the React frontend remain
independent workstreams and are not required to prepare the VM deployment.

## Provider eligibility check

`Check-AzureEligibility.ps1` is strictly read-only. It uses only Azure CLI
account/provider/location queries and has no provider-registration, resource
creation, update, deletion, deployment, or subscription-selection operation.
It reports only public provider names, registration states, and the requested
location result. CLI error bodies and account identifiers are discarded.

Run it only from an authenticated Azure CLI session:

```powershell
./infra/azure/Check-AzureEligibility.ps1 -Location eastus
```

The VM path normally requires `Microsoft.Compute`, `Microsoft.Network`, and
`Microsoft.Storage`. Monitoring and secret-store providers are reported as
optional checks and do not authorize adding those services. Any registration
retry must be a separately approved, explicit operator action outside this
read-only checker.

The current checkout cannot establish live registration state when Azure CLI is
not installed or authenticated. Treat the checker output as the source of
truth immediately before an approved registration action.

## VM deployment gates

1. Confirm subscription eligibility, provider states, VM size availability,
   region availability, and quota.
2. Create no Azure resources until cost and security review is approved.
3. Use [the VM Compose configuration](../vm/docker-compose.production.yml),
   [the reverse-proxy configuration](../vm/Caddyfile), and a root-owned
   runtime environment file outside the repository.
4. Build and scan the backend image from the existing `backend/Dockerfile`.
5. Validate `/health` and `/health/data-freshness` against approved, isolated
   test databases.
6. Verify OLTP and warehouse connection isolation and read-only warehouse
   privileges.
7. Back up both PostgreSQL databases before any migration or rollout and test
   restore procedures in an isolated location.

No item above authorizes provisioning, merging, or pushing.
