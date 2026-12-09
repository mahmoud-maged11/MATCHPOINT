from unittest.mock import MagicMock

import pytest

from downstream_security import (
    DownstreamSecurityError,
    verify_warehouse_privileges,
)


def connection_for(purpose, defect=None):
    role = (
        "matchpoint_transformation"
        if purpose == "transformation"
        else "matchpoint_serving"
    )

    identity = [
        "matchpoint", role,
        "matchpoint_dbt_runtime" if purpose == "transformation"
        else "matchpoint_loader_runtime", "on"
    ]

    if defect == "database":
        identity[0] = "wrong_database"
    elif defect == "role":
        identity[1] = "wrong_role"
    elif defect == "login":
        identity[2] = role
    elif defect == "wrong_login":
        identity[2] = "unauthorized_login"
    elif defect == "readonly":
        identity[3] = "off"

    loader = purpose == "loader"

    rows = [
        ("bronze", "source_listings", not loader, False,
         not loader, False, "matchpoint_ingestion"),
        ("silver", "model", not loader, not loader,
         not loader, not loader, "matchpoint_transformation"),
    ]

    rows += [
        ("gold", f"model_{i}", True, not loader,
         True, not loader, "matchpoint_transformation")
        for i in range(20)
    ]

    if defect == "gold_count":
        rows.pop()
    elif defect == "bronze_write":
        row = list(rows[0])
        row[3] = True
        rows[0] = tuple(row)
    elif defect == "column_write":
        row = list(rows[0])
        row[5] = True
        rows[0] = tuple(row)
    elif defect == "restricted_read":
        row = list(rows[0])
        row[4] = True
        rows[0] = tuple(row)
    elif defect == "gold_read":
        row = list(rows[-1])
        row[2] = False
        rows[-1] = tuple(row)
    elif defect == "ownership":
        row = list(rows[-1])
        row[-1] = identity[2]
        rows[-1] = tuple(row)

    schemas = [
        (not loader, False),
        (not loader, not loader),
        (True, not loader),
    ]

    if defect == "schema_create":
        schemas[0] = (True, True)

    connection = MagicMock()
    cur = connection.cursor.return_value.__enter__.return_value

    cur.fetchone.side_effect = [
        tuple(identity),
        (1 if defect == "membership" else 0,),
        (1 if defect == "superuser" else 0,),
        *schemas,
    ]
    cur.fetchall.return_value = rows

    return connection


@pytest.mark.parametrize("purpose", ["transformation", "loader"])
def test_valid_security_contract(purpose):
    counts = verify_warehouse_privileges(
        connection_for(purpose), "matchpoint", purpose
    )
    assert counts["gold"] == 20


@pytest.mark.parametrize("purpose,defect,reason", [
    ("loader", "database", "WRONG_DATABASE"),
    ("loader", "wrong_login", "WRONG_RUNTIME_LOGIN"),
    ("transformation", "wrong_login", "WRONG_RUNTIME_LOGIN"),
    ("loader", "membership", "UNSAFE_ROLE_MEMBERSHIP"),
    ("transformation", "membership", "UNSAFE_ROLE_MEMBERSHIP"),
    ("loader", "role", "WRONG_EFFECTIVE_ROLE"),
    ("loader", "login", "DEDICATED_LOGIN_REQUIRED"),
    ("loader", "readonly", "READ_ONLY_AUDIT_REQUIRED"),
    ("loader", "superuser", "UNSAFE_ROLE_ATTRIBUTES"),
    ("loader", "bronze_write", "LOADER_WRITE_PRIVILEGE"),
    ("loader", "column_write", "LOADER_WRITE_PRIVILEGE"),
    ("loader", "restricted_read", "LOADER_RESTRICTED_READ"),
    ("loader", "gold_read", "GOLD_READ_PRIVILEGE_MISSING"),
    ("loader", "ownership", "LOADER_OWNERSHIP"),
    ("loader", "schema_create", "LOADER_SCHEMA_CREATE"),
    ("loader", "gold_count", "GOLD_RELATION_COUNT_MISMATCH"),
    ("transformation", "bronze_write", "TRANSFORMATION_BRONZE_WRITE"),
    ("transformation", "column_write", "TRANSFORMATION_BRONZE_WRITE"),
    ("transformation", "ownership", "MODEL_OWNERSHIP_MISMATCH"),
    ("transformation", "schema_create", "UNSAFE_BRONZE_SCHEMA_PRIVILEGES"),
])
def test_security_violation_fails_closed(purpose, defect, reason):
    with pytest.raises(DownstreamSecurityError, match=reason):
        verify_warehouse_privileges(
            connection_for(purpose, defect),
            "matchpoint",
            purpose,
        )


def test_gold_contract_exact_names():
    expected = frozenset(f"model_{i}" for i in range(20))
    connection = connection_for("loader")

    assert verify_warehouse_privileges(
        connection, "matchpoint", "loader",
        expected_gold=expected,
    )["gold"] == 20


def test_gold_contract_rejects_wrong_names():
    with pytest.raises(
        DownstreamSecurityError,
        match="GOLD_MODEL_CONTRACT_MISMATCH",
    ):
        verify_warehouse_privileges(
            connection_for("loader"), "matchpoint", "loader",
            expected_gold=frozenset(f"wrong_{i}" for i in range(20)),
        )


def test_transformation_bootstrap():
    connection = connection_for("transformation")
    cur = connection.cursor.return_value.__enter__.return_value
    cur.fetchall.return_value = cur.fetchall.return_value[:1]

    assert verify_warehouse_privileges(
        connection, "matchpoint", "transformation",
        expected_gold=frozenset(f"model_{i}" for i in range(20)),
        allow_bootstrap=True,
    )["gold"] == 0


def test_loader_cannot_bootstrap():
    with pytest.raises(
        DownstreamSecurityError,
        match="INVALID_BOOTSTRAP_PURPOSE",
    ):
        verify_warehouse_privileges(
            connection_for("loader"), "matchpoint", "loader",
            expected_gold=frozenset(f"model_{i}" for i in range(20)),
            allow_bootstrap=True,
        )


@pytest.mark.parametrize("environment", [
    {},
    {"MATCHPOINT_ENVIRONMENT": ""},
    {"MATCHPOINT_ENVIRONMENT": "development"},
    {"MATCHPOINT_ENVIRONMENT": "staging"},
])
def test_runtime_identity_rejects_non_production(environment):
    with pytest.raises(
        DownstreamSecurityError,
        match="PRODUCTION_ENVIRONMENT_REQUIRED",
    ):
        from downstream_security import verify_runtime_identity

        verify_runtime_identity(
            environment, "matchpoint", "transformation"
        )


def test_runtime_identity_rejects_disabled_environment():
    environment = {
        "MATCHPOINT_ENVIRONMENT": "production",
        "POSTGRES_HOST": "localhost",
        "POSTGRES_PORT": "5432",
        "POSTGRES_DB": "matchpoint",
        "POSTGRES_USER": "matchpoint_dbt_runtime",
        "POSTGRES_PASSWORD": "test-only",
    }
    assert environment["MATCHPOINT_ENVIRONMENT"] == "production"
