"""Small PostgreSQL writer for the accepted Bronze v3 collection contract."""
import json
import os
from datetime import datetime, timezone
from uuid import uuid4

from scrapers.utils.hashing import generate_content_hash


CONTRACT_VERSION = "3.0.0"
HASH_VERSION = 1
ACTIVE_SOURCES = frozenset({"wuzzuf", "forasna", "egyincs", "itida", "nti", "devpost"})


class _JsonValue:
    def __init__(self, value):
        self.adapted = value


def connect():
    import psycopg2

    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "matchpoint"),
        user=os.getenv("POSTGRES_USER", "matchpoint"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        connect_timeout=10,
    )


def mark_run_failed(*, run_id, error_type):
    """Finalize a registered running collection with sanitized error metadata."""
    from uuid import UUID

    try:
        normalized = str(UUID(str(run_id)))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("collection run ID must be a UUID") from exc

    safe_type = (
        error_type
        if isinstance(error_type, str)
        and error_type.isascii()
        and error_type.isidentifier()
        and len(error_type) <= 80
        else "CollectionError"
    )

    conn = connect()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE bronze.collection_runs "
                    "SET status='failed', finished_at=NOW(), error_message=%s "
                    "WHERE run_id=%s AND status='running'",
                    (safe_type, normalized),
                )
                updated = cur.rowcount
        return updated == 1
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def persist_running_run(*, run_id, source, scope, mode, strategy):
    """Create the authoritative running evidence before source collection begins."""
    from uuid import UUID
    if source not in ACTIVE_SOURCES:
        raise ValueError("source is not operationally enabled")
    try:
        normalized = str(UUID(str(run_id)))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("collection run ID must be a UUID") from exc
    try:
        from psycopg2.extras import Json
    except ImportError:
        Json = _JsonValue
    conn = connect()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO bronze.collection_runs (run_id,source_name,collection_scope,collection_mode,status,"
                            "contract_version,hash_version,metadata) VALUES (%s,%s,%s,%s,'running',%s,%s,%s)",
                            (normalized, source, scope, mode, CONTRACT_VERSION, HASH_VERSION,
                             Json({"load_strategy": strategy})))
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return normalized


def persist_collection(opportunities, *, source, scope, mode, strategy, status="completed", run_id=None, invalid_records=()):
    """Persist one collection atomically; return allowlisted evidence for Airflow."""
    if source not in ACTIVE_SOURCES:
        raise ValueError("source is not operationally enabled")
    if status not in {"completed", "partial", "failed", "aborted"}:
        raise ValueError("invalid collection status")
    if strategy not in {"bounded", "full", "incremental"}:
        raise ValueError("invalid load strategy")
    try:
        from psycopg2.extras import Json
    except ImportError:
        Json = _JsonValue
    if run_id is None:
        raise ValueError("authoritative collection run ID is required")
    from uuid import UUID
    try:
        run_id = str(UUID(str(run_id)))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("collection run ID must be a UUID") from exc
    import os
    from scrapers.storage.rejection_policy import RejectionPolicy

    invalid_records = tuple(invalid_records)
    rejections = []
    if invalid_records:
        key = os.environ.get("REJECTION_FINGERPRINT_KEY", "")
        policy = RejectionPolicy(key.encode("utf-8"))
        for record in invalid_records:
            if record.run_id != run_id or record.source_name != source:
                raise ValueError("Invalid record run identity mismatch")
            rejections.append((record, policy.sanitize(record)))
        if status == "completed":
            status = "partial"

    now = datetime.now(timezone.utc)
    conn = connect()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("SELECT status,source_name,collection_scope,collection_mode,metadata "
                            "FROM bronze.collection_runs WHERE run_id=%s FOR UPDATE", (run_id,))
                existing_run = cur.fetchone()
                if existing_run is None:
                    cur.execute("INSERT INTO bronze.collection_runs (run_id,source_name,collection_scope,collection_mode,status,"
                                "records_received,contract_version,hash_version,metadata) "
                                "VALUES (%s,%s,%s,%s,'running',%s,%s,%s,%s)",
                                (run_id, source, scope, mode, len(opportunities), CONTRACT_VERSION, HASH_VERSION,
                                 Json({"load_strategy": strategy})))
                elif (existing_run[0] != "running" or existing_run[1] != source or existing_run[2] != scope
                      or existing_run[3] != mode
                      or existing_run[4].get("load_strategy") != strategy):
                    raise ValueError("collection run identity conflicts with persisted metadata")
                import hashlib
                import json

                for record, safe in rejections:
                    evidence = {
                        "source_opportunity_id": safe.source_opportunity_id,
                        "source_url": safe.source_url,
                        "failure_stage": safe.failure_stage,
                        "error_code": safe.error_code,
                        "record_payload": safe.record_payload,
                    }
                    rejection_hash = hashlib.sha256(
                        ("matchpoint:rejection:v1|" + json.dumps(
                            evidence, sort_keys=True, ensure_ascii=False,
                            separators=(",", ":"), allow_nan=False
                        )).encode("utf-8")
                    ).hexdigest()
                    cur.execute(
                        "INSERT INTO bronze.invalid_records "
                        "(collection_run_id,source_opportunity_id,source_url,"
                        "failure_stage,error_code,error_message,error_details,"
                        "record_payload,rejection_hash,observed_at) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                        "ON CONFLICT (collection_run_id,rejection_hash) DO NOTHING",
                        (run_id, safe.source_opportunity_id, safe.source_url,
                         safe.failure_stage, safe.error_code, safe.error_message,
                         Json({}), Json(safe.record_payload), rejection_hash,
                         record.collected_at),
                    )
                inserted = 0
                for item in opportunities:
                    if (item.source_name != source
                            or not isinstance(item.source_opportunity_id, str)
                            or not item.source_opportunity_id.strip()
                            or "\x00" in item.source_opportunity_id):
                        raise ValueError("collected item has incompatible source identity")
                    data = item.model_dump(mode="json")
                    normalized = {k: v for k, v in data.items() if k != "source_url"}
                    normalized["source_url"] = str(item.source_url)
                    payload = item.model_dump(mode="json")
                    content_hash = generate_content_hash(item)
                    cur.execute(
                        "INSERT INTO bronze.source_listings (source_name, source_opportunity_id, source_identity_key, source_url, "
                        "title, organization, description, opportunity_type, location, work_modes, employment_types, categories, "
                        "experience_level, experience_level_raw, experience_years_min, experience_years_max, education_level, "
                        "required_skills, requirements, salary_min, salary_max, currency, salary_period, published_at, published_at_raw, "
                        "published_at_precision, deadline, deadline_raw, deadline_precision, status, source_status_raw, collected_at, "
                        "first_seen_at, last_seen_at, content_hash, hash_version, last_collection_run_id, raw_payload) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                        "ON CONFLICT (source_name, source_identity_key) DO UPDATE SET "
                        "source_url=EXCLUDED.source_url,title=EXCLUDED.title,organization=EXCLUDED.organization,description=EXCLUDED.description,"
                        "opportunity_type=EXCLUDED.opportunity_type,location=EXCLUDED.location,work_modes=EXCLUDED.work_modes,"
                        "employment_types=EXCLUDED.employment_types,categories=EXCLUDED.categories,experience_level=EXCLUDED.experience_level,"
                        "experience_level_raw=EXCLUDED.experience_level_raw,experience_years_min=EXCLUDED.experience_years_min,"
                        "experience_years_max=EXCLUDED.experience_years_max,education_level=EXCLUDED.education_level,"
                        "required_skills=EXCLUDED.required_skills,requirements=EXCLUDED.requirements,salary_min=EXCLUDED.salary_min,"
                        "salary_max=EXCLUDED.salary_max,currency=EXCLUDED.currency,salary_period=EXCLUDED.salary_period,"
                        "published_at=EXCLUDED.published_at,published_at_raw=EXCLUDED.published_at_raw,"
                        "published_at_precision=EXCLUDED.published_at_precision,deadline=EXCLUDED.deadline,deadline_raw=EXCLUDED.deadline_raw,"
                        "deadline_precision=EXCLUDED.deadline_precision,status=EXCLUDED.status,source_status_raw=EXCLUDED.source_status_raw,"
                        "collected_at=EXCLUDED.collected_at,last_seen_at=EXCLUDED.last_seen_at,content_hash=EXCLUDED.content_hash,"
                        "last_collection_run_id=EXCLUDED.last_collection_run_id,raw_payload=EXCLUDED.raw_payload,updated_at=NOW(),"
                        "content_version=bronze.source_listings.content_version + CASE WHEN "
                        "bronze.source_listings.content_hash IS DISTINCT FROM EXCLUDED.content_hash THEN 1 ELSE 0 END "
                        "RETURNING source_listing_id, content_version, (xmax = 0) AS inserted",
                        _listing_values(item, source, run_id, payload, content_hash, Json),
                    )
                    listing_id, version, was_inserted = cur.fetchone()
                    if was_inserted:
                        cur.execute(
                            "INSERT INTO bronze.source_listing_history (source_listing_id,content_version,content_hash,hash_version,contract_version,collection_run_id,standardized_payload,observed_at) "
                            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                            (listing_id, version, content_hash, HASH_VERSION, CONTRACT_VERSION, run_id, Json(normalized), now),
                        )
                        cur.execute("INSERT INTO bronze.ingestion_observations "
                                    "(source_listing_id,collection_run_id,observation_hash,observed_at,outcome) "
                                    "VALUES (%s,%s,%s,%s,'inserted')",
                                    (listing_id, run_id, content_hash, now))
                        inserted += 1
                    else:
                        cur.execute("SELECT observation_hash,outcome FROM bronze.ingestion_observations "
                                    "WHERE source_listing_id=%s AND collection_run_id=%s FOR UPDATE",
                                    (listing_id, run_id))
                        same_run = cur.fetchone()
                        if same_run is not None:
                            if same_run[0] != content_hash:
                                raise ValueError("listing content changed within one collection run")
                            inserted += int(same_run[1] in {"inserted", "updated"})
                            continue
                        cur.execute("SELECT content_hash,content_version FROM bronze.source_listing_history "
                                    "WHERE source_listing_id=%s ORDER BY content_version DESC LIMIT 1 FOR UPDATE",
                                    (listing_id,))
                        previous = cur.fetchone()
                        if previous is None:
                            raise RuntimeError("listing history is missing for an existing listing")
                        if previous[0] != content_hash:
                            cur.execute(
                                "INSERT INTO bronze.source_listing_history (source_listing_id,content_version,content_hash,hash_version,contract_version,collection_run_id,standardized_payload,observed_at) "
                                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                                (listing_id, version, content_hash, HASH_VERSION, CONTRACT_VERSION, run_id, Json(normalized), now),
                            )
                            outcome = "updated"
                            inserted += 1
                        else:
                            outcome = "unchanged"
                        cur.execute("INSERT INTO bronze.ingestion_observations "
                                    "(source_listing_id,collection_run_id,observation_hash,observed_at,outcome) "
                                    "VALUES (%s,%s,%s,%s,%s)",
                                    (listing_id, run_id, content_hash, now, outcome))
                cur.execute(
                    "SELECT COUNT(*) FILTER (WHERE outcome='inserted'),"
                    "COUNT(*) FILTER (WHERE outcome='updated'),"
                    "COUNT(*) FILTER (WHERE outcome='unchanged') "
                    "FROM bronze.ingestion_observations WHERE collection_run_id=%s",
                    (run_id,),
                )
                inserted, updated, unchanged = cur.fetchone()
                cur.execute(
                    "SELECT COUNT(*) FROM bronze.invalid_records WHERE collection_run_id=%s",
                    (run_id,),
                )
                rejected = cur.fetchone()[0]
                cur.execute(
                    "UPDATE bronze.collection_runs SET status=%s,finished_at=NOW(),"
                    "records_received=%s,records_inserted=%s,records_updated=%s,"
                    "records_unchanged=%s,records_invalid=%s WHERE run_id=%s",
                    (status, len(opportunities) + len(invalid_records),
                     inserted, updated, unchanged, rejected, run_id),
                )
        return {"run_id": run_id, "source_name": source, "collection_scope": scope, "status": status,
                "contract_version": CONTRACT_VERSION, "hash_version": HASH_VERSION, "load_strategy": strategy,
                "accepted": inserted + updated + unchanged, "rejected": rejected, "persistence_status": "finalized"}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _listing_values(item, source, run_id, payload, content_hash, Json):
    return (source, item.source_opportunity_id, f"id:{item.source_opportunity_id}", str(item.source_url), item.title,
            item.organization, item.description, item.opportunity_type, item.location, Json(item.work_modes or []),
            Json(item.employment_types or []), Json(item.categories or []), item.experience_level, item.experience_level_raw,
            item.experience_years_min, item.experience_years_max, item.education_level, Json(item.required_skills or []),
            item.requirements, item.salary_min, item.salary_max, item.currency, item.salary_period, item.published_at,
            item.published_at_raw, item.published_at_precision, item.deadline, item.deadline_raw, item.deadline_precision,
            item.status, item.source_status_raw, item.collected_at, item.collected_at, item.collected_at, content_hash,
            HASH_VERSION, run_id, Json(payload))
