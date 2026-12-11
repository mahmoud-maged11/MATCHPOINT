"""Read-only Power BI serving contract check; no Power BI application changes."""
import contextlib
import io
import json
import os
import re
import sys


def verify():
    import clickhouse_connect
    sys.path[:0] = ["/opt/airflow/dags", "/opt/matchpoint/clickhouse_loader"]
    from downstream_orchestration import release_id_for
    from serving_views import load_contract, projection, identifier

    run_id = sys.argv[1]
    assert re.fullmatch(r"manual__full_egress_acceptance_[0-9a-f]{32}", run_id)
    assert os.environ["CH_HOST"] == "mp-downstream-ch-1b984359495b4a0fb968caaff605b79f"
    assert os.environ["CH_DATABASE"] == "mp_airflow_v3_4a0fb968caaf"
    client = clickhouse_connect.get_client(
        host=os.environ["CH_HOST"], port=int(os.environ.get("CH_PORT", "8123")),
        username=os.environ["CH_USER"], password=os.environ["CH_PASSWORD"],
        database=os.environ["CH_DATABASE"], settings={"readonly": 1},
    )
    try:
        expected = release_id_for(run_id)
        pointer = client.query("SELECT release_id, status, table_count FROM __active_release").result_rows
        assert len(pointer) == 1 and pointer[0] == (expected, "published", 20)
        coverage = client.query("SELECT operational_contract_version, operational_collection_units FROM __active_release").result_rows
        assert coverage == [("matchpoint-operational-v4", 5)]
        policy = client.query("SELECT is_active_collection,is_analytics_eligible,is_current_opportunity_eligible FROM dim_sources WHERE source_name='itida'").result_rows
        assert len(policy) == 1 and tuple(bool(x) for x in policy[0]) == (False, True, True)
        historical_count = client.query("SELECT total_source_listings FROM mart_opportunities_by_source WHERE source_name='itida'").result_rows
        assert len(historical_count) == 1 and int(historical_count[0][0]) >= 245
        marker = client.query("SELECT release_id FROM vw_active_release_info").result_rows
        assert marker == [(expected,)]
        contract = load_contract()
        checked_columns = 0
        for view, columns in contract.items():
            result = client.query(f"SELECT * FROM {identifier(view)} LIMIT 0")
            assert set(result.column_names) == set(columns)
            schema = dict(client.query(
                "SELECT name,type FROM system.columns WHERE database={db:String} AND table={view:String}",
                parameters={"db": os.environ["CH_DATABASE"], "view": view},
            ).result_rows)
            for name, expected_type in columns.items():
                # Serving outputs must already satisfy consumer types without further casts.
                assert projection(name, expected_type, schema[name]) == identifier(name)
                checked_columns += 1
        assert client.query("SELECT release_id FROM __active_release").result_rows == [(expected,)]
        return {"powerbi_serving_contract": "PASSED", "views_checked": len(contract),
                "columns_checked": checked_columns, "active_release_matches_run": True,
                "powerbi_application_modified": False, "historical_itida_eligible": True, "active_collection_units": 5}
    finally:
        client.close()


if __name__ == "__main__":
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            result = verify()
        print(json.dumps(result, sort_keys=True))
    except Exception:
        print(json.dumps({"powerbi_serving_contract": "FAILED", "details": "suppressed"}))
        raise SystemExit(1)
