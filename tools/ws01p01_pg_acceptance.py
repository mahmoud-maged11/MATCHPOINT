"""Focused WS01-P01 Bronze integration against the existing isolated acceptance DB."""
import contextlib
import io
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scrapers.models import Opportunity
from scrapers.storage import bronze


def main():
    expected_host = "mp-ws01p00-pg-89d0931cfe0d4322845a36217df47f0c"
    if (os.getenv("WS01P00_DB_HOST") != expected_host or
            os.getenv("WS01P00_DB_NAME") != "mp_accept" or
            os.getenv("WS01P00_DB_USER") != "mp_accept"):
        raise RuntimeError("isolated_target_validation_failed")
    os.environ.update(POSTGRES_HOST=expected_host, POSTGRES_PORT="5432",
                      POSTGRES_DB="mp_accept", POSTGRES_USER="mp_accept",
                      POSTGRES_PASSWORD=os.environ["WS01P00_DB_PASSWORD"])
    migration = ROOT / "database" / "migrations" / "008_allow_grant_opportunity_type.sql"
    sql = re.sub(r"(?im)^\s*(?:BEGIN|COMMIT)\s*;\s*$", "", migration.read_text(encoding="utf-8"))
    with bronze.connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM public.matchpoint_schema_migrations WHERE version='008'")
            if cur.fetchone() is None:
                cur.execute(sql)
                cur.execute("INSERT INTO public.matchpoint_schema_migrations (version) VALUES ('008')")
    marker = "ws01p01-" + uuid4().hex
    item = Opportunity(source_name="itida", source_opportunity_id=marker,
                       source_url="https://itida.gov.eg/English/Programs/acceptance/Pages/default.aspx",
                       title="Isolated grant acceptance", organization="ITIDA",
                       opportunity_type="grant", status="unknown",
                       collected_at=datetime.now(timezone.utc), raw_payload={"fixture": True})
    run_ids = []
    for status in ("partial", "completed"):
        run_id = str(uuid4())
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            evidence = bronze.persist_collection([item], source="itida", scope="default",
                                                  mode="live", strategy="full", status=status,
                                                  run_id=run_id)
        if evidence["status"] != status or evidence["run_id"] != run_id:
            raise RuntimeError("persisted_evidence_mismatch")
        run_ids.append(run_id)
    with bronze.connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT status,contract_version,metadata->>'load_strategy' "
                        "FROM bronze.collection_runs WHERE run_id=%s", (run_ids[0],))
            partial = cur.fetchone()
            cur.execute("SELECT status,contract_version,metadata->>'load_strategy' "
                        "FROM bronze.collection_runs WHERE run_id=%s", (run_ids[1],))
            completed = cur.fetchone()
            cur.execute("SELECT opportunity_type FROM bronze.source_listings "
                        "WHERE source_name='itida' AND source_opportunity_id=%s", (marker,))
            listing = cur.fetchone()
    if (partial != ("partial", bronze.CONTRACT_VERSION, "full") or
            completed != ("completed", bronze.CONTRACT_VERSION, "full") or
            listing != ("grant",)):
        raise RuntimeError("bronze_status_or_type_mismatch")
    print("scenario=isolated_grant_partial_and_completed_persistence; result=pass")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("scenario=isolated_grant_partial_and_completed_persistence; result=fail; error_type="
              + type(exc).__name__, file=sys.stderr)
        raise SystemExit(1)
