"""Airflow adapter for the MATCHPOINT downstream lifecycle.

The deployment runtime remains an upstream coordination decision. This module
therefore uses compatibility imports and keeps all substantive behavior in
``downstream_orchestration`` for independent testing.
"""

from __future__ import annotations

import hashlib
import json
import os
import re

from datetime import datetime, timedelta, timezone
from uuid import UUID

from downstream_orchestration import (
    ConfigurationError,
    EnvironmentConfig,
    REQUIRED_COLLECTION_UNIT_KEYS,
    REQUIRED_COLLECTION_UNITS,
    HISTORICAL_RECOVERY_REQUIRED_UNIT_KEYS,
    HISTORICAL_RECOVERY_REQUIRED_UNITS,
    RunIdentity,
    execute_protected_lifecycle,
    validate_environment,
    validate_run_identity,
    verify_backend_analytical_consumption,
    verify_active_release,
    verify_runtime_git_provenance,
    verify_operational_evidence,
    _load_protected_executor,
)


try:
    from airflow.sdk import DAG
except ImportError:  # Airflow 2 compatibility.
    try:
        from airflow import DAG
    except ImportError:
        DAG = None


try:
    from airflow.providers.standard.operators.python import PythonOperator
except ImportError:  # Airflow 2 compatibility.
    try:
        from airflow.operators.python import PythonOperator
    except ImportError:
        PythonOperator = None


DAG_ID = "matchpoint_downstream"


def _validate_handoff_units(conf: dict, identity: RunIdentity) -> None:
    """Validate the versioned active or historical collection-unit handoff."""

    if conf.get("ready_for_dbt") is not True:
        raise ConfigurationError("upstream handoff must be ready for dbt")

    historical_policy = identity.historical_recovery_policy

    if historical_policy is not None:
        from historical_recovery import POLICY_ID

        if historical_policy != POLICY_ID:
            raise ConfigurationError("Unknown historical recovery policy")

        if identity.allow_partial:
            raise ConfigurationError("General partial publication is forbidden")

        if conf.get("all_sources_complete") is not False:
            raise ConfigurationError("Historical recovery is not a fresh complete load")

        if conf.get("trigger_enabled") is not False:
            raise ConfigurationError("Historical recovery requires manual execution")

        if conf.get("coverage_status") != "historical_partial":
            raise ConfigurationError("Historical coverage status is required")

        if conf.get("load_strategy") != "full":
            raise ConfigurationError("Historical recovery requires full collection strategy")
    else:
        from matchpoint_ingestion.registry import (
            HANDOFF_SCHEMA_VERSION,
            OPERATIONAL_CONTRACT_VERSION,
        )

        if conf.get("handoff_schema_version") != HANDOFF_SCHEMA_VERSION:
            raise ConfigurationError("Operational handoff schema version is unsupported")
        if conf.get("operational_contract_version") != OPERATIONAL_CONTRACT_VERSION:
            raise ConfigurationError("Operational collection contract version is unsupported")

    if historical_policy is None:
        if conf.get("load_strategy") not in ("full", "recurring"):
            raise ConfigurationError("Operational handoff requires full or recurring strategy")
        if conf.get("all_sources_complete") is not True:
            raise ConfigurationError("Operational handoff requires complete coverage")
        if identity.allow_partial:
            raise ConfigurationError("Operational partial publication is forbidden")
        if identity.contract_version != "3.0.0" or identity.hash_version != 1:
            raise ConfigurationError("Operational data contract mismatch")
        if any(UUID(run_id).int == 0 for run_id in identity.bronze_run_ids):
            raise ConfigurationError("Zero Bronze UUID is forbidden")

    raw_sources = conf.get("sources")
    if not isinstance(raw_sources, dict):
        raise ConfigurationError("sources must be a JSON object")
    expected_units = (
        HISTORICAL_RECOVERY_REQUIRED_UNITS
        if historical_policy is not None
        else REQUIRED_COLLECTION_UNITS
    )
    expected_keys = (
        HISTORICAL_RECOVERY_REQUIRED_UNIT_KEYS
        if historical_policy is not None
        else REQUIRED_COLLECTION_UNIT_KEYS
    )
    if set(raw_sources) != expected_keys:
        raise ConfigurationError(
            f"sources must contain exactly {len(expected_keys)} contract collection units"
        )
    if len(identity.bronze_run_ids) != len(expected_units):
        raise ConfigurationError(
            f"bronze_run_ids must contain exactly {len(expected_units)} contract UUIDs"
        )

    expected_by_key = {
        source if scope == "default" else f"{source}.{scope}": (source, scope)
        for source, scope in expected_units
    }
    observed_ids: set[str] = set()
    for unit_key, (expected_source, expected_scope) in expected_by_key.items():
        metadata = raw_sources[unit_key]
        if not isinstance(metadata, dict):
            raise ConfigurationError(f"handoff metadata for {unit_key} is invalid")
        try:
            run_id = str(UUID(str(metadata.get("run_id"))))
        except (ValueError, AttributeError, TypeError) as error:
            raise ConfigurationError(
                f"handoff metadata for {unit_key} has an invalid run ID"
            ) from error
        if run_id not in identity.bronze_run_ids or run_id in observed_ids:
            raise ConfigurationError(
                f"handoff metadata for {unit_key} does not match a unique Bronze run"
            )
        if (
            metadata.get("source_name") != expected_source
            or metadata.get("collection_scope") != expected_scope
        ):
            raise ConfigurationError(
                f"handoff metadata for {unit_key} has incompatible collection identity"
            )
        if metadata.get("operation") != "collection":
            raise ConfigurationError(
                f"handoff metadata for {unit_key} is not a collection run"
            )
        if historical_policy is not None and unit_key == "bayt":
            from historical_recovery import EXPECTED_RUNS

            expected = EXPECTED_RUNS.get(run_id)

            if (
                expected is None
                or expected["status"] != "partial"
                or metadata.get("status") != "partial"
                or metadata.get("coverage_status") != "historical_partial"
            ):
                raise ConfigurationError("Invalid Bayt historical handoff")
        elif metadata.get("status") != "completed":
            raise ConfigurationError(
                f"handoff metadata for {unit_key} is not completed"
            )
        if metadata.get("persistence_status") != "finalized":
            raise ConfigurationError(
                f"handoff metadata for {unit_key} is not finalized"
            )
        if metadata.get("contract_version") != identity.contract_version:
            raise ConfigurationError(
                f"handoff metadata for {unit_key} has an incompatible Contract version"
            )
        if metadata.get("hash_version") != identity.hash_version:
            raise ConfigurationError(
                f"handoff metadata for {unit_key} has an incompatible hash version"
            )
        observed_ids.add(run_id)

    if observed_ids != set(identity.bronze_run_ids):
        raise ConfigurationError("handoff unit IDs do not match bronze_run_ids")


def _run_conf(context: dict) -> dict:
    dag_run = context.get("dag_run")
    conf = getattr(dag_run, "conf", None) if dag_run is not None else None
    return dict(conf or {})


def _identity_from_context(context: dict) -> RunIdentity:
    conf = _run_conf(context)
    dag_run = context.get("dag_run")
    if "workflow_run_id" in conf:
        workflow_run_id = conf["workflow_run_id"]
    else:
        workflow_run_id = getattr(dag_run, "run_id", "")

    raw_bronze_run_ids = conf.get("bronze_run_ids")
    if not isinstance(raw_bronze_run_ids, list):
        raise ConfigurationError("bronze_run_ids must be a JSON array")
    bronze_run_ids = tuple(raw_bronze_run_ids)

    git_sha = conf.get("git_sha", os.environ.get("MATCHPOINT_GIT_SHA", ""))
    contract_version = conf.get(
        "contract_version",
        os.environ.get("MATCHPOINT_CONTRACT_VERSION", "3.0.0"),
    )
    raw_hash_version = conf.get(
        "hash_version",
        os.environ.get("MATCHPOINT_HASH_VERSION", "1"),
    )
    if "hash_version" in conf and (
        type(raw_hash_version) is not int
        or isinstance(raw_hash_version, bool)
    ):
        raise ConfigurationError("hash_version must be a JSON integer")
    try:
        hash_version = int(raw_hash_version)
    except (TypeError, ValueError) as error:
        raise ConfigurationError("hash_version must be an integer") from error

    allow_partial = conf.get(
        "allow_partial",
        os.environ.get("MATCHPOINT_ALLOW_PARTIAL", "0")
        in {"1", "true", "yes"},
    )
    if type(allow_partial) is not bool:
        raise ConfigurationError("allow_partial must be a JSON boolean")
    if "workflow_run_id" in conf and not isinstance(workflow_run_id, str):
        raise ConfigurationError("workflow_run_id must be text")
    if not isinstance(git_sha, str):
        raise ConfigurationError("git_sha must be text")
    if not isinstance(contract_version, str):
        raise ConfigurationError("contract_version must be text")
    historical_policy = conf.get("historical_recovery_policy")

    if historical_policy is not None:
        if not isinstance(historical_policy, str):
            raise ConfigurationError("Historical recovery policy must be text")

        if conf.get("allow_partial") is not False:
            raise ConfigurationError("Historical recovery requires explicit strict mode")

    identity = validate_run_identity(
        RunIdentity(
            workflow_run_id=workflow_run_id,
            git_sha=git_sha,
            bronze_run_ids=bronze_run_ids,
            contract_version=contract_version,
            hash_version=hash_version,
            allow_partial=allow_partial,
            historical_recovery_policy=historical_policy,
        )
    )
    _validate_handoff_units(conf, identity)
    return identity


def _connect_postgres(config: EnvironmentConfig):
    import psycopg

    return psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        dbname=config.expected_database,
        user=os.environ.get("POSTGRES_USER", "matchpoint"),
        password=os.environ.get("POSTGRES_PASSWORD", ""),
        connect_timeout=10,
        application_name="matchpoint_airflow_downstream",
        autocommit=True,
    )


def validate_environment_and_run_identity(**context):
    config = validate_environment(EnvironmentConfig.from_environment())
    identity = _identity_from_context(context)
    runtime_git_sha = verify_runtime_git_provenance(
        config.repo_root,
        identity.git_sha,
    )
    if identity.historical_recovery_policy is None:
        with _connect_postgres(config) as connection:
            connection.execute(
                "SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"
            )
            verify_operational_evidence(
                config, identity, _run_conf(context), connection
            )

    return {
        "workflow_run_id": identity.workflow_run_id,
        "git_sha": identity.git_sha,
        "runtime_git_sha": runtime_git_sha,
        "git_sha_verified": True,
        "bronze_run_ids": identity.bronze_run_ids,
        "dbt_target": config.dbt_target,
        "expected_database": config.expected_database,
    }


def publication_recovery_options(config, identity, context):
    raw = os.environ.get("MATCHPOINT_PUBLICATION_RECOVERY")
    if raw is None:
        verify_runtime_git_provenance(config.repo_root, identity.git_sha)
        return {}
    try:
        proof = json.loads(raw)
        prior = context["ti"].xcom_pull(task_ids="validate_environment_and_run_identity")
        if (
            proof["workflow_run_id"] != identity.workflow_run_id
            or proof["downstream_run_id"] != context["dag_run"].run_id
            or proof["handoff_git_sha"] != identity.git_sha
            or sorted(proof["bronze_run_ids"]) != sorted(identity.bronze_run_ids)
            or prior["git_sha_verified"] is not True
            or prior["runtime_git_sha"] != identity.git_sha
            or prior["workflow_run_id"] != identity.workflow_run_id
            or prior["expected_database"] != config.expected_database
            or sorted(prior["bronze_run_ids"]) != sorted(identity.bronze_run_ids)
            or identity.historical_recovery_policy is not None
            or not re.fullmatch(r"[a-f0-9]{64}", proof["gold_sha256"])
        ):
            raise ValueError
        verify_runtime_git_provenance(config.repo_root, proof["runtime_git_sha"])
    except (KeyError, AttributeError, TypeError, ValueError, IndexError):
        raise ConfigurationError("Publication recovery binding is invalid") from None

    def verify_gold(connection):
        from downstream_security import load_gold_contract

        digest = hashlib.sha256()
        for table in sorted(load_gold_contract(config.repo_root)):
            if not re.fullmatch(r"[a-z_][a-z0-9_]*", table):
                raise ConfigurationError("Invalid Gold relation")
            digest.update((table + "\n").encode())
            with connection.cursor() as cursor:
                cursor.execute(
                    f'SELECT to_jsonb(t)::text FROM gold."{table}" t '
                    'ORDER BY (to_jsonb(t)::text) COLLATE "C"'
                )
                for row, in cursor:
                    digest.update(row.encode() + b"\n")
        if digest.hexdigest() != proof["gold_sha256"]:
            raise ConfigurationError("Existing Gold fingerprint does not match recovery evidence")

    def provision_serving(connection, release):
        from downstream_orchestration import run_monitored_command

        script = config.loader_script.with_name("provision_serving_views.py")
        command = [str(config.loader_python), str(script), "--release-id", release]
        run_monitored_command(
            command, config.repo_root, connection,
            _load_protected_executor(config.repo_root).verify_session,
            timeout_seconds=config.subprocess_timeout_seconds,
        )

    return {"verify_existing_gold": verify_gold, "provision_recovery_serving": provision_serving}


def protected_transform_to_publication(**context):
    config = EnvironmentConfig.from_environment()
    identity = _identity_from_context(context)
    recovery = publication_recovery_options(config, identity, context)
    result = execute_protected_lifecycle(
        config,
        identity,
        lambda: _connect_postgres(config),
        operational_handoff=_run_conf(context),
        **recovery,
    )
    return {
        "workflow_run_id": result.workflow_run_id,
        "release_id": result.release_id,
        "dbt_stages": result.dbt_stages,
        "active_release": dict(result.active_release),
    }


def verify_backend_consumption(**context):
    ti = context.get("ti")
    publication = (
        ti.xcom_pull(task_ids="protected_transform_to_publication")
        if ti is not None
        else None
    )
    if not isinstance(publication, dict) or not isinstance(
        publication.get("release_id"), str
    ):
        raise ConfigurationError("Published release identity is unavailable")
    config = validate_environment(EnvironmentConfig.from_environment())
    base_url = os.environ.get("MATCHPOINT_BACKEND_BASE_URL", "")
    return verify_backend_analytical_consumption(
        base_url,
        expected_release_id=publication["release_id"],
        release_checker=lambda: verify_active_release(config),
    )


def mark_completion(**context):
    del context
    return {"status": "completed"}


def build_dag():
    if DAG is None or PythonOperator is None:
        return None

    dag_kwargs = dict(
        dag_id=DAG_ID,
        start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
        catchup=False,
        max_active_runs=1,
        default_args={"retries": 0},
        tags=["matchpoint", "downstream", "clickhouse"],
        dagrun_timeout=timedelta(
            minutes=int(os.environ.get("MATCHPOINT_DAG_TIMEOUT_MINUTES", "30"))
        ),
    )
    try:
        dag = DAG(schedule=None, **dag_kwargs)
    except TypeError:  # Older Airflow 2 constructor compatibility.
        dag = DAG(schedule_interval=None, **dag_kwargs)

    with dag:
        validate = PythonOperator(
            task_id="validate_environment_and_run_identity",
            python_callable=validate_environment_and_run_identity,
        )
        transform_publish = PythonOperator(
            task_id="protected_transform_to_publication",
            python_callable=protected_transform_to_publication,
            execution_timeout=timedelta(
                minutes=int(
                    os.environ.get("MATCHPOINT_TASK_TIMEOUT_MINUTES", "30")
                )
            ),
        )
        backend = PythonOperator(
            task_id="verify_backend_analytical_consumption",
            python_callable=verify_backend_consumption,
        )
        completion = PythonOperator(
            task_id="pipeline_completion",
            python_callable=mark_completion,
        )
        validate >> transform_publish >> backend >> completion
    return dag


if DAG is not None and PythonOperator is not None:
    matchpoint_downstream = build_dag()
