"""Small PostgreSQL writer for the accepted Bronze v3 collection contract."""
import json
import os
from datetime import datetime, timezone
from uuid import uuid4

from scrapers.utils.hashing import generate_content_hash
from scrapers.incremental_window import (
    format_utc,
    parse_checkpoint_watermark,
)


CONTRACT_VERSION = "3.0.0"
HASH_VERSION = 1
ACTIVE_SOURCES = frozenset({"wuzzuf", "egyincs", "itida", "nti", "devpost"})


class _JsonValue:
    def __init__(self, value):
        self.adapted = value



from contextlib import contextmanager


@contextmanager
def _write_connection(run_id):
    import sys
    from uuid import UUID
    from scrapers.storage.connection_context import (
        get_protected_connection,
    )
    from scrapers.storage.persistence_guard import persistence_guard

    protected = get_protected_connection()

    if protected is None:
        connection = connect()
        try:
            yield connection
        finally:
            connection.close()
        return

    with persistence_guard(
        sys.modules[__name__],
        UUID(str(run_id)),
    ) as connection:
        connection.autocommit = False
        try:
            yield connection
        finally:
            connection.rollback()
            connection.autocommit = True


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



def _normalize_checkpoint(checkpoint):
    """Validate a UTC watermark and its compare-and-swap predecessor."""
    from uuid import UUID

    allowed = (
        {"type", "value"},
        {"type", "value", "expected_previous_run_id"},
    )
    if not isinstance(checkpoint, dict) or set(checkpoint) not in allowed:
        raise ValueError("invalid checkpoint structure")
    if checkpoint["type"] != "timestamp":
        raise ValueError("unsupported checkpoint type")

    parsed = parse_checkpoint_watermark(checkpoint["value"])
    return "timestamp", {"modified_gmt": format_utc(parsed)}


def get_checkpoint(*, source, scope):
    """Read the committed checkpoint for one source and collection scope."""
    if source not in ACTIVE_SOURCES:
        raise ValueError("source is not operationally enabled")
    if not isinstance(scope, str) or not scope.strip():
        raise ValueError("invalid collection scope")

    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT checkpoint_type, checkpoint_value, last_successful_run_id "
                "FROM bronze.source_checkpoints "
                "WHERE source_name=%s AND collection_scope=%s",
                (source, scope),
            )
            row = cur.fetchone()

        if row is None:
            return None

        return {
            "type": row[0],
            "value": row[1],
            "last_successful_run_id": str(row[2]),
        }
    finally:
        conn.close()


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

    with _write_connection(normalized) as conn:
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



def persist_running_run(
    *, run_id, source, scope, mode, strategy, checkpoint_intent=None
):
    """Create authoritative running evidence before source collection."""
    from uuid import UUID

    if source not in ACTIVE_SOURCES:
        raise ValueError("source is not operationally enabled")

    try:
        normalized = str(UUID(str(run_id)))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("collection run ID must be a UUID") from exc

    if strategy == "incremental":
        from scrapers.checkpoint_intent import CheckpointIntent

        if not isinstance(checkpoint_intent, CheckpointIntent):
            raise ValueError("incremental run requires checkpoint intent")

        checkpoint_intent.validate_binding(
            run_id=normalized,
            source_name=source,
            collection_scope=scope,
        )
    elif checkpoint_intent is not None:
        raise ValueError("checkpoint intent requires incremental strategy")

    metadata = {"load_strategy": strategy}
    if checkpoint_intent is not None:
        metadata["checkpoint_intent"] = checkpoint_intent.to_metadata()

    try:
        from psycopg2.extras import Json
    except ImportError:
        Json = _JsonValue

    with _write_connection(normalized) as conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO bronze.collection_runs "
                        "(run_id,source_name,collection_scope,collection_mode,status,"
                        "contract_version,hash_version,metadata) "
                        "VALUES (%s,%s,%s,%s,'running',%s,%s,%s)",
                        (
                            normalized,
                            source,
                            scope,
                            mode,
                            CONTRACT_VERSION,
                            HASH_VERSION,
                            Json(metadata),
                        ),
                    )
        except Exception:
            conn.rollback()
            raise


    return normalized

def persist_collection(
    opportunities, *, source, scope, mode, strategy,
    status="completed", run_id=None, invalid_records=(),
    checkpoint=None, checkpoint_intent=None, completion_evidence=None,
):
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
    from scrapers.storage.rejection_policy import RejectionPolicy, valid_egyincs_rejection_evidence

    from scrapers.checkpoint_intent import CheckpointIntent

    if strategy == "incremental":
        if not isinstance(checkpoint_intent, CheckpointIntent):
            raise ValueError(
                "incremental finalization requires checkpoint intent"
            )

        checkpoint_intent.validate_binding(
            run_id=run_id,
            source_name=source,
            collection_scope=scope,
        )

        if checkpoint is not None:
            raise ValueError(
                "incremental checkpoint must come from checkpoint intent"
            )

        if status not in {"completed", "partial"}:
            raise ValueError("invalid incremental finalization status")

        normalized_checkpoint = None

    else:
        if checkpoint is not None or checkpoint_intent is not None:
            raise ValueError(
                "checkpoint and intent require incremental strategy"
            )
        normalized_checkpoint = None

    expected_previous_run_id = (
        str(checkpoint_intent.previous_run_id)
        if checkpoint_intent is not None
        and checkpoint_intent.previous_run_id is not None
        else None
    )

    expected_previous_watermark = (
        checkpoint_intent.previous_watermark.astimezone(
            timezone.utc
        ).strftime("%Y-%m-%dT%H:%M:%SZ")
        if checkpoint_intent is not None
        else None
    )

    if (
        strategy == "incremental"
        and status == "completed"
        and not invalid_records
    ):
        target = checkpoint_intent.target_watermark

        normalized_checkpoint = _normalize_checkpoint({
            "type": "timestamp",
            "value": {
                "modified_gmt": target.astimezone(
                    timezone.utc
                ).strftime("%Y-%m-%dT%H:%M:%SZ")
            },
        })

    invalid_records = tuple(invalid_records)
    rejections = []
    if invalid_records:
        key = os.environ.get("REJECTION_FINGERPRINT_KEY", "")
        policy = RejectionPolicy(key.encode("utf-8"))
        for record in invalid_records:
            if record.run_id != run_id or record.source_name != source:
                raise ValueError("Invalid record run identity mismatch")
            rejections.append((record, policy.sanitize(record)))
        if status == "completed" and not valid_egyincs_rejection_evidence(
            source=source, scope=scope, strategy=strategy,
            opportunities=opportunities, invalid_records=invalid_records,
            evidence=completion_evidence,
        ):
            status = "partial"

    rejection_completion = None
    if status == "completed" and invalid_records:
        if not valid_egyincs_rejection_evidence(
            source=source, scope=scope, strategy=strategy,
            opportunities=opportunities, invalid_records=invalid_records,
            evidence=completion_evidence,
        ):
            raise ValueError("completed rejection evidence is invalid")
        rejection_completion = {key: completion_evidence[key] for key in (
            "policy", "stop_reason", "source_fetched", "source_accepted",
            "source_invalid", "duplicates", "unpublished",
        )}

    if strategy == "incremental" and status == "completed" and normalized_checkpoint is None:
        raise ValueError("completed incremental persistence requires verified coverage")

    now = datetime.now(timezone.utc)
    with _write_connection(run_id) as conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT status,source_name,collection_scope,collection_mode,metadata "
                                "FROM bronze.collection_runs WHERE run_id=%s FOR UPDATE", (run_id,))
                    existing_run = cur.fetchone()
                    if existing_run is None:
                        if strategy == "incremental":
                            raise ValueError(
                                "incremental run must be registered with its intent"
                            )

                        cur.execute("INSERT INTO bronze.collection_runs (run_id,source_name,collection_scope,collection_mode,status,"
                                    "records_received,contract_version,hash_version,metadata) "
                                    "VALUES (%s,%s,%s,%s,'running',%s,%s,%s,%s)",
                                    (run_id, source, scope, mode, len(opportunities), CONTRACT_VERSION, HASH_VERSION,
                                     Json({"load_strategy": strategy})))
                    elif (existing_run[0] != "running" or existing_run[1] != source or existing_run[2] != scope
                          or existing_run[3] != mode
                          or existing_run[4].get("load_strategy") != strategy):
                        raise ValueError("collection run identity conflicts with persisted metadata")

                    if strategy == "incremental":
                        try:
                            persisted_intent = CheckpointIntent.from_metadata(
                                existing_run[4]["checkpoint_intent"]
                            )
                        except (KeyError, TypeError, ValueError) as exc:
                            raise ValueError(
                                "registered checkpoint intent is missing or invalid"
                            ) from exc

                        if persisted_intent != checkpoint_intent:
                            raise ValueError(
                                "registered checkpoint intent does not match finalization"
                            )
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
                        identifier = item.source_opportunity_id
                        if identifier != identifier.strip():
                            raise ValueError("source identity has boundary whitespace")
                        try:
                            identifier_bytes = identifier.encode("utf-8")
                        except UnicodeEncodeError:
                            raise ValueError("source identity has invalid Unicode") from None
                        if len(identifier_bytes) > 512:
                            raise ValueError("source identity exceeds byte limit")
                        if (
                            source == "devpost"
                            and item.source_status_raw == "upcoming"
                            and item.description is None
                        ):
                            cur.execute(
                                "SELECT description FROM bronze.source_listings "
                                "WHERE source_name=%s AND source_identity_key=%s "
                                "FOR UPDATE",
                                (source, f"id:{identifier}"),
                            )
                            previous_description = cur.fetchone()

                            if (
                                previous_description is not None
                                and previous_description[0]
                            ):
                                raise ValueError(
                                    "Incomplete Devpost observation would erase known description"
                                )

                        observed_payload = None
                        if (source == "egyincs" and scope == "jobs" and strategy == "full"
                                and item.organization is None
                                and item.raw_payload.get("company_enrichment_status") == "authorization_unavailable"):
                            observed_payload = item.model_dump(mode="json")
                            cur.execute(
                                "SELECT organization, raw_payload #>> '{raw_payload,company_id}', source_opportunity_id "
                                "FROM bronze.source_listings WHERE source_name=%s AND source_identity_key=%s FOR UPDATE",
                                (source, f"id:{identifier}"),
                            )
                            previous_company = cur.fetchone()
                            current_company_id = item.raw_payload.get("company_id")
                            if (previous_company is not None and previous_company[0]
                                    and current_company_id is not None
                                    and previous_company[1] == str(current_company_id)
                                    and previous_company[2] == identifier):
                                item = item.model_copy(update={
                                    "organization": previous_company[0],
                                    "raw_payload": {**item.raw_payload,
                                        "organization_value_origin": "previous_same_company_observation"},
                                })

                        data = item.model_dump(mode="json")
                        normalized = {k: v for k, v in data.items() if k != "source_url"}
                        normalized["source_url"] = str(item.source_url)
                        payload = observed_payload if observed_payload is not None else item.model_dump(mode="json")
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
                            "WHERE (EXCLUDED.collected_at > bronze.source_listings.last_seen_at "
                            "OR (EXCLUDED.collected_at = bronze.source_listings.last_seen_at "
                            "AND EXCLUDED.content_hash = bronze.source_listings.content_hash)) "
                            "AND NOT (EXCLUDED.source_name = 'devpost' "
                            "AND EXCLUDED.source_status_raw IS NOT DISTINCT FROM 'upcoming' "
                            "AND EXCLUDED.description IS NULL "
                            "AND NULLIF(BTRIM(bronze.source_listings.description), '') IS NOT NULL) "
                            "RETURNING source_listing_id, content_version, (xmax = 0) AS inserted",
                            _listing_values(item, source, run_id, payload, content_hash, Json),
                        )
                        persisted_listing = cur.fetchone()
                        if persisted_listing is None:
                            raise ValueError(
                                "stale or conflicting listing observation"
                            )
                        listing_id, version, was_inserted = persisted_listing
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
                    received = len(opportunities) + len(invalid_records)
                    accepted_count = inserted + updated + unchanged
                    if status == "completed" and invalid_records:
                        if (rejected != 1 or rejected != len(invalid_records)
                                or accepted_count != len(opportunities)
                                or received != accepted_count + rejected):
                            raise ValueError("completed rejection persistence counters do not reconcile")
                    cur.execute(
                        "UPDATE bronze.collection_runs SET status=%s,finished_at=NOW(),"
                        "records_received=%s,records_inserted=%s,records_updated=%s,"
                        "records_unchanged=%s,records_invalid=%s,"
                        "metadata=COALESCE(metadata,'{}'::jsonb) || %s WHERE run_id=%s",
                        (status, received, inserted, updated, unchanged, rejected,
                         Json({"rejection_acceptance": rejection_completion}) if rejection_completion else Json({}), run_id),
                    )

                    if normalized_checkpoint is not None:
                        if status != "completed" or invalid_records:
                            raise ValueError(
                                "checkpoint advancement requires a fully accepted run"
                            )

                        checkpoint_type, checkpoint_value = normalized_checkpoint

                        # Compare-and-swap: advance only from the exact predecessor
                        # observed before this collection started. A zero-row
                        # conditional upsert is a conflict, never a silent success.
                        cur.execute(
                            "SELECT checkpoint_type, checkpoint_value, last_successful_run_id "
                            "FROM bronze.source_checkpoints "
                            "WHERE source_name=%s AND collection_scope=%s FOR UPDATE",
                            (source, scope),
                        )
                        current_checkpoint = cur.fetchone()

                        if current_checkpoint is None:
                            if expected_previous_run_id is not None:
                                raise ValueError(
                                    "checkpoint predecessor no longer exists"
                                )
                        else:
                            if expected_previous_run_id is None:
                                raise ValueError(
                                    "bootstrap cannot replace an existing checkpoint"
                                )

                            if str(current_checkpoint[2]) != expected_previous_run_id:
                                raise ValueError(
                                    "checkpoint predecessor changed during collection"
                                )

                            current_type, current_value = _normalize_checkpoint({
                                "type": current_checkpoint[0],
                                "value": current_checkpoint[1],
                            })

                            if (
                                current_type != "timestamp"
                                or current_value["modified_gmt"]
                                != expected_previous_watermark
                            ):
                                raise ValueError(
                                    "checkpoint predecessor watermark mismatch"
                                )

                        cur.execute(
                            "INSERT INTO bronze.source_checkpoints "
                            "(source_name, collection_scope, checkpoint_type, "
                            "checkpoint_value, last_successful_run_id) "
                            "VALUES (%s,%s,%s,%s,%s) "
                            "ON CONFLICT (source_name, collection_scope) "
                            "DO UPDATE SET "
                            "checkpoint_type=EXCLUDED.checkpoint_type, "
                            "checkpoint_value=EXCLUDED.checkpoint_value, "
                            "last_successful_run_id=EXCLUDED.last_successful_run_id, "
                            "updated_at=NOW() "
                            "WHERE bronze.source_checkpoints.checkpoint_type="
                            "EXCLUDED.checkpoint_type "
                            "AND bronze.source_checkpoints.last_successful_run_id "
                            "IS NOT DISTINCT FROM %s "
                            "AND COALESCE("
                            "bronze.source_checkpoints.checkpoint_value->>'modified_gmt',"
                            "bronze.source_checkpoints.checkpoint_value->>'timestamp'"
                            ")::timestamptz "
                            "< (EXCLUDED.checkpoint_value"
                            "->>'modified_gmt')::timestamptz",
                            (
                                source, scope, checkpoint_type,
                                Json(checkpoint_value), run_id,
                                expected_previous_run_id,
                            ),
                        )
                        if cur.rowcount != 1:
                            raise ValueError("checkpoint update rejected; refusing to commit collection")


            return {"run_id": run_id, "source_name": source, "collection_scope": scope, "status": status,
                    "contract_version": CONTRACT_VERSION, "hash_version": HASH_VERSION, "load_strategy": strategy,
                    "accepted": inserted + updated + unchanged, "rejected": rejected, "persistence_status": "finalized",
                    "counters": {"received": len(opportunities) + len(invalid_records),
                                 "accepted": inserted + updated + unchanged,
                                 "rejected": rejected}}
        except Exception:
            conn.rollback()
            raise



def _listing_values(item, source, run_id, payload, content_hash, Json):
    return (source, item.source_opportunity_id, f"id:{item.source_opportunity_id}", str(item.source_url), item.title,
            item.organization, item.description, item.opportunity_type, item.location, (Json(item.work_modes) if item.work_modes is not None else None),
            (Json(item.employment_types) if item.employment_types is not None else None), (Json(item.categories) if item.categories is not None else None), item.experience_level, item.experience_level_raw,
            item.experience_years_min, item.experience_years_max, item.education_level, (Json(item.required_skills) if item.required_skills is not None else None),
            item.requirements, item.salary_min, item.salary_max, item.currency, item.salary_period, item.published_at,
            item.published_at_raw, item.published_at_precision, item.deadline, item.deadline_raw, item.deadline_precision,
            item.status, item.source_status_raw, item.collected_at, item.collected_at, item.collected_at, content_hash,
            HASH_VERSION, run_id, Json(payload))
