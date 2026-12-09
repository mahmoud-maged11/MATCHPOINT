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
        "matchpoint", role, "runtime_login", "on"
    ]

    if defect == "database":
        identity[0] = "wrong_database"
    elif defect == "role":
        identity[1] = "wrong_role"
    elif defect == "login":
        identity[2] = role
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
        row[-1] = "runtime_login"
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
