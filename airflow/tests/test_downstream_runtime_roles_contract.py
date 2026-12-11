import re
from pathlib import Path


def test_runtime_login_memberships_match_airflow_contract():
    sql = (
        Path(__file__).resolve().parents[2]
        / "database"
        / "downstream_runtime_roles.sql"
    ).read_text(encoding="utf-8")
    pairs = set(re.findall(r"\('([^']+)',\s*'([^']+)'\)", sql))

    assert pairs == {
        ("matchpoint_ingest_runtime", "matchpoint_ingestion"),
        ("matchpoint_dbt_runtime", "matchpoint_transformation"),
        ("matchpoint_loader_runtime", "matchpoint_serving"),
        ("matchpoint_backend_runtime", "matchpoint_serving"),
    }
    assert "WITH INHERIT FALSE, SET TRUE" in sql
    assert "SET role TO %L" in sql
    assert "UNSAFE_RUNTIME_ROLE_MEMBERSHIP" in sql
