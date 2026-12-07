import contextlib
import io
import json
import secrets
import sys
from uuid import uuid4

from scrapers.models import Opportunity
from scrapers.storage.rejection_policy import RejectionPolicy
from tools.ws01_p01_live import FACTORIES

UNITS = (
    "wuzzuf_jobs", "forasna_jobs",
    "egyincs_jobs", "egyincs_courses",
    "itida_programs_events", "nti_training",
    "devpost_hackathons",
)

def check(unit):
    try:
        run_id = str(uuid4())
        policy = RejectionPolicy(secrets.token_bytes(32))

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            scraper = FACTORIES[unit]()
            records = scraper.run(run_id=run_id)

        invalid = 0
        for item in records:
            Opportunity.model_validate(item.model_dump())
            if not item.source_opportunity_id or not item.source_opportunity_id.strip():
                invalid += 1
            json.dumps(item.model_dump(mode="json"), allow_nan=False)

        rejected = scraper.invalid_records
        rejection_identity_ok = all(
            record.run_id == run_id for record in rejected
        )

        for record in rejected:
            policy.sanitize(record)

        passed = (
            len(records) > 0
            and invalid == 0
            and scraper.run_id == run_id
            and rejection_identity_ok
            and getattr(scraper, "stop_reason", "") in {
                "requested_limit", "source_exhausted"
            }
            and scraper.stats.get("unsupported", 0) == 0
        )

        return {
            "unit": unit,
            "count": len(records),
            "invalid_contracts": invalid,
            "rejected": len(rejected),
            "run_identity_ok": scraper.run_id == run_id,
            "rejection_identity_ok": rejection_identity_ok,
            "passed": passed,
        }
    except Exception as exc:
        return {
            "unit": unit,
            "passed": False,
            "error_type": type(exc).__name__,
        }

if __name__ == "__main__":
    units = sys.argv[1:] or UNITS
    results = []
    for unit in units:
        result = check(unit)
        results.append(result)
        print(json.dumps(result), flush=True)

    passed = sum(r["passed"] for r in results)
    print(json.dumps({
        "passed_units": passed,
        "total_units": len(results),
        "database_writes": False,
    }))
    raise SystemExit(0 if passed == len(results) else 1)
