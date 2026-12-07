"""Run the WS01-P00 Bronze acceptance against the authorized disposable DB."""
import os
import sys
import contextlib
import io
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import psycopg2
from psycopg2.extras import Json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "airflow" / "dags"))

from database import warehouse_bootstrap
from scrapers.models import Opportunity
from scrapers.storage import bronze
from matchpoint_ingestion import gate, registry


_fixture_id = ""


def fixture(title="Acceptance opportunity", source_id=None):
    return Opportunity(
        source_name="wuzzuf", source_opportunity_id=source_id or _fixture_id,
        source_url="https://wuzzuf.net/jobs/acceptance-fixture", title=title,
        organization="Acceptance fixture", opportunity_type="job", location="Egypt",
        raw_payload={"fixture": True}, collected_at=datetime.now(timezone.utc),
    )


_stage = "initialization"
_scenario = None


def report(name, passed):
    global _scenario
    _scenario = name
    print(f"scenario={name}; result={'pass' if passed else 'fail'}")
    if not passed:
        raise AcceptanceFailure("scenario_assertion_failed")


class AcceptanceFailure(Exception):
    pass


def main():
    global _stage, _fixture_id
    _stage = "target_and_credential_validation"
    if os.getenv("WS01P00_DB_HOST") != "mp-ws01p00-pg-89d0931cfe0d4322845a36217df47f0c":
        raise RuntimeError("target_validation_failed")
    host = os.environ["WS01P00_DB_HOST"]
    user = os.environ["WS01P00_DB_USER"]
    password = os.environ["WS01P00_DB_PASSWORD"]
    database = os.environ["WS01P00_DB_NAME"]
    if database != "mp_accept" or user != "mp_accept":
        raise RuntimeError("database_identity_validation_failed")
    os.environ.update(POSTGRES_HOST=host, POSTGRES_PORT="5432", POSTGRES_DB=database,
                      POSTGRES_USER=user, POSTGRES_PASSWORD=password)
    _stage = "database_connection"
    with bronze.connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database(), current_user")
            identity = cur.fetchone()
    if identity != ("mp_accept", "mp_accept"):
        raise RuntimeError("database_identity_mismatch")
    _stage = "migration_execution"
    migration_dir = ROOT / "database" / "migrations"
    if len(list(migration_dir.glob("*.sql"))) != 8:
        raise RuntimeError("migration_inventory_failed")
    # Reuse the repository migration runner with its required path adapted in memory.
    original_dir = warehouse_bootstrap.Path
    class MigrationPath:
        def __new__(cls, value):
            return migration_dir if value == "/app/migrations" else original_dir(value)
    warehouse_bootstrap.Path = MigrationPath
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            warehouse_bootstrap.main()
    finally:
        warehouse_bootstrap.Path = original_dir
    _stage = "schema_verification"
    with bronze.connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM public.matchpoint_schema_migrations")
            applied = cur.fetchone()[0]
            cur.execute("SELECT to_regclass('bronze.collection_runs'),to_regclass('bronze.source_listings'),"
                        "to_regclass('bronze.source_listing_history'),to_regclass('bronze.ingestion_observations')")
            tables = cur.fetchone()
    report("eight_migrations_and_bronze_tables", applied == 8 and all(tables))

    _stage = "bronze_persistence_scenarios"
    _fixture_id = "ws01p00-" + uuid4().hex
    _scenario = None
    run1, run2, run3 = str(uuid4()), str(uuid4()), str(uuid4())
    a = fixture()
    first = bronze.persist_collection([a], source="wuzzuf", scope="default", mode="api", strategy="full", run_id=run1)
    report("authoritative_run_uuid_and_initial_insert", first["run_id"] == run1 and first["accepted"] == 1)
    with bronze.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT source_listing_id,content_version FROM bronze.source_listings WHERE source_name=%s AND source_opportunity_id=%s", ("wuzzuf", a.source_opportunity_id))
        listing_id, version1 = cur.fetchone()
    report("initial_content_version", version1 == 1)

    # Adapter contract rejects finalized runs; verify fail-closed behavior explicitly.
    try:
        bronze.persist_collection([a], source="wuzzuf", scope="default", mode="api", strategy="full", run_id=run1)
        same_run_rejected = False
    except ValueError:
        same_run_rejected = True
    report("finalized_same_run_replay_rejected", same_run_rejected)

    bronze.persist_collection([a], source="wuzzuf", scope="default", mode="api", strategy="full", run_id=run2)
    changed = fixture("Acceptance opportunity updated")
    bronze.persist_collection([changed], source="wuzzuf", scope="default", mode="api", strategy="full", run_id=run3)
    with bronze.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT content_version FROM bronze.source_listings WHERE source_listing_id=%s", (listing_id,))
        version3 = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM bronze.source_listing_history WHERE source_listing_id=%s", (listing_id,))
        history_count = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM bronze.ingestion_observations WHERE source_listing_id=%s", (listing_id,))
        observation_count = cur.fetchone()[0]
        cur.execute("SELECT run_id::text,status,contract_version,hash_version,metadata->>'load_strategy' FROM bronze.collection_runs WHERE run_id=%s", (run3,))
        persisted = cur.fetchone()
    report("cross_run_replay_and_version_progression", version3 == 2)
    report("history_and_observation_integrity", history_count == 2 and observation_count == 3)
    report("persisted_run_identity_contract", persisted == (run3,"completed","3.0.0",1,"full"))

    unit = next(u for u in registry.all_units() if u.key == "wuzzuf")
    handoff = gate.build_gate_result(
        params={"sources":["wuzzuf"],"endpoints":[],"load_strategy":"full"},
        results={"wuzzuf":{"operation":"collection","run_id":run3,"status":"completed","persistence_status":"finalized","accepted":1,"rejected":0}},
        persisted_runs={"wuzzuf":{"run_id":persisted[0],"source_name":persisted[1] if False else "wuzzuf","collection_scope":"default","status":persisted[1],"contract_version":persisted[2],"hash_version":persisted[3],"load_strategy":persisted[4]}},
        still_running=[],workflow_run_id="ws01p00-acceptance",logical_date=None,git_sha="acceptance-test",
    )
    report("airflow_gate_accepts_persisted_evidence", "wuzzuf" in handoff["sources"])
    try:
        gate.build_gate_result(params={"sources":["wuzzuf"],"endpoints":[],"load_strategy":"full"},
                              results={"wuzzuf":{"operation":"collection","run_id":run3,"status":"failed","persistence_status":"pending"}},
                              persisted_runs={"wuzzuf":{}},still_running=[],workflow_run_id="x",logical_date=None,git_sha="x")
        invalid_handoff_rejected = False
    except gate.GateClosed:
        invalid_handoff_rejected = True
    report("invalid_handoff_rejected", invalid_handoff_rejected)

    rollback_id = str(uuid4())
    bad = fixture("Rollback fixture")
    bad.source_opportunity_id = ""
    try:
        bronze.persist_collection([fixture("Rollback fixture"), bad], source="wuzzuf", scope="default", mode="api", strategy="full", run_id=rollback_id)
        rolled_back = False
    except Exception:
        rolled_back = True
    with bronze.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM bronze.collection_runs WHERE run_id=%s", (rollback_id,))
        rollback_rows = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM bronze.source_listings WHERE source_name=%s AND source_opportunity_id=%s",
                    ("wuzzuf", _fixture_id))
        listings = cur.fetchone()[0]
    report("transaction_rollback", rolled_back and rollback_rows == 0)
    report("fixture_listing_count", listings == 1)
    _stage = "rejection_acceptance"
    import secrets
    from scrapers.utils.invalid_records import InvalidRecord

    os.environ["REJECTION_FINGERPRINT_KEY"] = secrets.token_hex(32)

    rejection_run = str(uuid4())
    record = InvalidRecord(
        run_id=rejection_run,
        source_name="wuzzuf",
        raw_payload={"api_id": "123", "private_field": "synthetic-sensitive-value"},
        error_type="ValidationError",
        error_message="synthetic-sensitive-value",
    )

    result = bronze.persist_collection(
        [changed], source="wuzzuf", scope="default",
        mode="api", strategy="full", run_id=rejection_run,
        invalid_records=[record, record],
    )

    report("rejection_summary", result["accepted"] == 1
           and result["rejected"] == 1
           and result["status"] == "partial")

    with bronze.connect() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT records_received,records_inserted,records_updated,"
            "records_unchanged,records_invalid FROM bronze.collection_runs "
            "WHERE run_id=%s", (rejection_run,)
        )
        counters = cur.fetchone()

        cur.execute(
            "SELECT failure_stage,error_code,error_message,record_payload "
            "FROM bronze.invalid_records WHERE collection_run_id=%s",
            (rejection_run,)
        )
        rows = cur.fetchall()

    report("persisted_counters", counters == (3, 0, 0, 1, 1))
    report("rejection_deduplication", len(rows) == 1)
    report("rejection_stage", rows[0][:2] == ("validation", "ValidationError"))
    report("sanitized_rejection",
           "synthetic-sensitive-value" not in str(rows)
           and "private_field" not in rows[0][3])

    _stage = "final_acceptance"
    print("summary=complete; live_scraping=not_performed")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        category = "scenario_assertion_failed" if isinstance(exc, AcceptanceFailure) else "database_or_contract_error"
        scenario = f"; scenario={_scenario}" if _scenario else ""
        print(f"failed_stage={_stage}; failure_category={category}{scenario}; exit_code=1")
        raise SystemExit(1)
