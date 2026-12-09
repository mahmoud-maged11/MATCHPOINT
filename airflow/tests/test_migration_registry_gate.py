import pytest

from downstream_security import (
    DownstreamSecurityError,
    verify_migration_registry,
)


class RegistryConnection:
    def __init__(self, versions=None, error=None):
        self.versions = versions
        self.error = error
        self.queries = []

    def execute(self, sql):
        self.queries.append(sql)
        if self.error is not None:
            raise self.error
        return self

    def fetchall(self):
        return [(version,) for version in self.versions]


def test_all_required_migrations_accepted():
    connection = RegistryConnection(
        [f"{n:03d}" for n in range(1, 12)]
    )
    verify_migration_registry(connection)
    assert len(connection.queries) == 1


def test_missing_migration_rejected():
    connection = RegistryConnection(
        [f"{n:03d}" for n in range(1, 11)]
    )
    with pytest.raises(
        DownstreamSecurityError,
        match="REQUIRED_WAREHOUSE_MIGRATIONS_MISSING",
    ):
        verify_migration_registry(connection)


def test_registry_permission_failure_rejected():
    connection = RegistryConnection(
        error=PermissionError("denied")
    )
    with pytest.raises(
        DownstreamSecurityError,
        match="MIGRATION_REGISTRY_UNAVAILABLE",
    ):
        verify_migration_registry(connection)


def test_registry_query_is_read_only():
    connection = RegistryConnection(
        [f"{n:03d}" for n in range(1, 12)]
    )
    verify_migration_registry(connection)
    assert connection.queries == [
        "SELECT version FROM public.matchpoint_schema_migrations"
    ]
