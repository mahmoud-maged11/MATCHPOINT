"""Fast contract tests for the ClickHouse loader (no database required)."""
import json
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

import gold_loader
from gold_loader import (
    ACTIVE_OPERATIONAL_CONTRACT_VERSION,
    ACTIVE_OPERATIONAL_UNITS,
    GOLD_TABLES,
    PublicationSessionLostError,
    assert_expected_active_release,
    assert_release_artifacts_available,
    build_columns,
    convert,
    cleanup_candidate_artifacts,
    _candidate_manifest_name,
    _reconcile_orphaned_candidates,
    _run_failure_cleanup_preserving_original,
    ddl,
    _create_candidate_table,
    json_value,
    load,
    publish_release,
    rollback_release,
    row_fingerprint,
    type_for,
    validate_table_selection,
    _verify_operational_coverage,
)


class DiagnosticTests(unittest.TestCase):
    def test_operational_evidence_uses_secure_uuid_array_function(self):
        class Cursor:
            def __enter__(self): return self
            def __exit__(self, *_): return False
            def execute(self, sql, params):
                self.sql = sql
                self.params = params
            def fetchone(self): return (False,)
        cursor = Cursor()
        with self.assertRaises(ValueError):
            gold_loader._verify_operational_coverage(SimpleNamespace(cursor=lambda: cursor), contract_version=ACTIVE_OPERATIONAL_CONTRACT_VERSION, run_ids=[f"00000000-0000-4000-8000-{i:012d}" for i in range(1, 6)])
        self.assertIn("matchpoint_evidence.verify_operational_runs_v4(%s::uuid[])", cursor.sql)
        self.assertEqual(len(cursor.params[0]), 5)

    def test_outlier_date_preserves_exact_value(self):
        from gold_loader import Column
        columns = gold_loader.build_columns([("calendar_date", "date", "date", None, None)], "dim_dates")
        self.assertEqual(columns, [Column("calendar_date", "Nullable(String)", False)])
        self.assertEqual(gold_loader.convert(date(9999, 12, 31), "date", "date", "calendar_date"), "9999-12-31")
        extreme = datetime(9999, 12, 31, tzinfo=timezone.utc)
        self.assertEqual(gold_loader.convert(extreme, "timestamp with time zone", "timestamptz", "deadline"), "9999-12-31T00:00:00+00:00")
        ordinary = datetime(2026, 12, 6, tzinfo=timezone.utc)
        ordinary_iso = gold_loader.convert(ordinary, "timestamp with time zone", "timestamptz", "deadline")
        extreme_iso = gold_loader.convert(extreme, "timestamp with time zone", "timestamptz", "deadline")
        self.assertEqual(ordinary_iso, "2026-12-06T00:00:00+00:00")
        self.assertLess(ordinary_iso, extreme_iso)
        self.assertIsNone(gold_loader.convert(None, "timestamp with time zone", "timestamptz", "deadline"))
        self.assertEqual(gold_loader.row_fingerprint([extreme]), gold_loader.row_fingerprint([extreme_iso]))
        self.assertEqual(gold_loader.row_fingerprint([date(9999, 12, 31)]), gold_loader.row_fingerprint(["9999-12-31"]))

    def test_stage_and_sensitive_message_redaction(self):
        def _publish_release_locked():
            raise ValueError("password=secret connection=private")

        with patch.object(gold_loader.log, "error") as logged:
            try:
                _publish_release_locked()
            except ValueError:
                gold_loader._sanitized_loader_exception()
        message = logged.call_args.args[0]
        self.assertIn("stage=_publish_release_locked", message)
        self.assertIn("type=ValueError", message)
        self.assertNotIn("secret", message)
        self.assertNotIn("private", message)

    def test_unknown_type_and_invalid_metadata_are_omitted(self):
        class SensitiveError(Exception):
            code = "password=secret"
            pgcode = "SECRET"

        with patch.object(gold_loader.log, "error") as logged:
            try:
                raise SensitiveError("token=private")
            except SensitiveError:
                gold_loader._sanitized_loader_exception()
        self.assertIn("type=Other", logged.call_args.args[0])
        self.assertNotIn("secret", logged.call_args.args[0].lower())
        self.assertNotIn("private", logged.call_args.args[0])


class FakeClickHouse:
    def __init__(self, tables, pointer_rows=None, pointer_values=None):
        self.tables = set(tables)
        self.pointer_rows = list(pointer_rows or [])
        self.pointer_values = dict(pointer_values or {})
        self.manifest_owner_tokens = {}
        self.manifest_metadata = {}
        self.pointer_timestamps = {}
        self.publication_audit_rows = []
        self.commands = []
        self.queries = []
        self.inserts = []

    def query(self, sql, parameters=None):
        self.queries.append(sql)
        class Result:
            def __init__(self, value):
                self.first_row = (value,)
                self.result_rows = []
        if "FROM system.tables" in sql:
            result = Result(0)
            result.result_rows = [
                (name,) for name in sorted(self.tables)
                if name.startswith("__active_release__")
            ]
            return result
        if "FROM system.databases" in sql:
            return Result(1)
        if "SELECT owner_token" in sql:
            name = sql.split("`.`")[-1].split("`")[0]
            result = Result(0)
            if name in self.manifest_owner_tokens:
                result.result_rows = [(self.manifest_owner_tokens[name],)]
            else:
                result.result_rows = []
            return result
        if "SELECT table_count, status" in sql and "__publication_manifest" in sql:
            result = Result(0)
            result.result_rows = [
                (row[2], row[3])
                for row in self.publication_audit_rows
                if row[0] == parameters["release"]
            ]
            return result
        if "SELECT published_at FROM" in sql:
            name = sql.split("FROM ", 1)[1].split(" LIMIT", 1)[0]
            name = name.rsplit(".", 1)[1].strip("`")
            result = Result(0)
            if name in self.pointer_timestamps:
                result.result_rows = [(self.pointer_timestamps[name],)]
            return result
        if "SELECT release_id, table_count, status" in sql:
            name = sql.split("`.`")[-1].split("`")[0]
            result = Result(0)
            rows = self.pointer_values.get(
                name,
                self.pointer_rows if name == "__active_release" else [],
            )
            result.result_rows = [
                row if len(row) >= 3 else (row[0], len(GOLD_TABLES), "published")
                for row in rows
            ]
            return result
        if "SELECT release_id, owner_token, status, validated_tables" in sql:
            name = sql.split("`.`")[-1].split("`")[0]
            result = Result(0)
            metadata = self.manifest_metadata.get(name)
            if metadata is not None:
                result.result_rows = [metadata]
            return result
        if "SELECT release_id" in sql:
            result = Result(0)
            relation = sql.split("FROM ", 1)[1].split(" LIMIT", 1)[0]
            name = relation.rsplit(".", 1)[1].strip("`")
            result.result_rows = list(
                self.pointer_values.get(
                    name,
                    self.pointer_rows if name == "__active_release" else [],
                )
            )
            return result
        if "EXISTS TABLE" in sql:
            name = sql.split("`.`")[-1].split("`")[0]
            return Result(name in self.tables)
        return Result(0)

    def command(self, sql):
        self.commands.append(sql)
        if sql.startswith("CREATE TABLE"):
            self.tables.add(sql.split("`.`")[-1].split("`")[0])
        elif sql.startswith("EXCHANGE TABLES"):
            parts = [part.strip() for part in sql.removeprefix("EXCHANGE TABLES ").split(" AND ")]
            left = parts[0].split("`.`")[-1].split("`")[0]
            right = parts[1].split("`.`")[-1].split("`")[0]
            self.tables.remove(left); self.tables.remove(right)
            self.tables.update((left, right))
            self.pointer_values[left], self.pointer_values[right] = (
                self.pointer_values.get(right, []),
                self.pointer_values.get(left, []),
            )
            left_time = self.pointer_timestamps.pop(left, None)
            right_time = self.pointer_timestamps.pop(right, None)
            if right_time is not None:
                self.pointer_timestamps[left] = right_time
            if left_time is not None:
                self.pointer_timestamps[right] = left_time
        elif sql.startswith("RENAME TABLE"):
            text = sql.removeprefix("RENAME TABLE ")
            old, new = text.split(" TO ")
            old = old.split("`.`")[-1].split("`")[0]
            new = new.split("`.`")[-1].split("`")[0]
            self.tables.remove(old); self.tables.add(new)
            if old in self.pointer_values:
                self.pointer_values[new] = self.pointer_values.pop(old)
            if old in self.pointer_timestamps:
                self.pointer_timestamps[new] = self.pointer_timestamps.pop(old)
        elif sql.startswith("DROP TABLE IF EXISTS"):
            name = sql.split("`.`")[-1].split("`")[0]
            self.tables.discard(name)
            self.pointer_values.pop(name, None)
            self.pointer_timestamps.pop(name, None)

    def insert(self, table, rows, column_names, database):
        self.inserts.append((table, rows, column_names, database))
        if table.startswith("__candidate_manifest__"):
            self.manifest_owner_tokens[table] = str(rows[0][1])
            self.manifest_metadata[table] = (
                str(rows[0][0]),
                str(rows[0][1]),
                str(rows[0][3]),
                str(rows[0][4]),
                bool(rows[0][5]),
                str(rows[0][6]),
            )
        elif table.startswith("__active_release"):
            self.pointer_values[table] = [(rows[0][0],)]
            self.pointer_timestamps[table] = rows[0][column_names.index("published_at")]
        elif table == "__publication_manifest":
            self.publication_audit_rows.extend(tuple(row) for row in rows)


class FakePostgres:
    def __init__(self):
        self.calls = []
        self.closed = 0
        self.backend_pid = 1001
        self.lock_owned = True
        self.lock_database = 4242
        self.lock_type = "advisory"
        self.lock_mode = "ExclusiveLock"
        self.lock_granted = True
        self.lock_classid = 1
        self.lock_objid = 2
        self.lock_objsubid = 1
        self.last_sql = ""
        self.rollback_error = None
        self.close_error = None
        self.unlock_error = None
        self.collection_run_rows = []

    class Cursor:
        def __init__(self, owner):
            self.owner = owner

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, sql, params=None):
            self.owner.last_sql = sql
            self.owner.calls.append((sql, params))
            if "pg_advisory_unlock(" in sql and self.owner.unlock_error is not None:
                raise self.owner.unlock_error

        def fetchone(self):
            if "matchpoint_evidence.verify_operational_runs" in self.owner.last_sql:
                ids = set(self.owner.calls[-1][1][0])
                rows = [
                    row for row in self.owner.collection_run_rows
                    if str(row[0]) in ids
                ]
                now = datetime.now(timezone.utc)
                units = {(row[1], row[2]) for row in rows}

                valid = (
                    len(ids) == 5
                    and len(rows) == 5
                    and units == ACTIVE_OPERATIONAL_UNITS
                    and {str(row[0]) for row in rows} == ids
                    and all(
                        row[3] == "completed"
                        and row[4] is not None
                        and row[5] is not None
                        and row[4] <= row[5] <= now
                        and now - row[4] <= timedelta(hours=72)
                        and row[6] == "3.0.0"
                        and row[7] == 1
                        and row[8] == "full"
                        for row in rows
                    )
                )
                return (valid,)
            if "FROM pg_locks" in self.owner.last_sql:
                if not self.owner.lock_owned:
                    return None
                return (
                    self.owner.backend_pid,
                    "matchpoint",
                    self.owner.backend_pid,
                    self.owner.lock_database,
                    self.owner.lock_type,
                    self.owner.lock_mode,
                    self.owner.lock_granted,
                    self.owner.lock_classid,
                    self.owner.lock_objid,
                    self.owner.lock_objsubid,
                )
            if "pg_try_advisory_lock" in self.owner.last_sql:
                return (True,)
            if "pg_advisory_unlock" in self.owner.last_sql:
                return (True,)
            return (True,)

        def fetchall(self):
            if "FROM bronze.collection_runs" in self.owner.last_sql:
                return list(self.owner.collection_run_rows)
            return []

    def cursor(self):
        return self.Cursor(self)

    def rollback(self):
        self.calls.append(("ROLLBACK", None))
        if self.rollback_error is not None:
            raise self.rollback_error

    def close(self):
        self.calls.append(("CLOSE", None))
        self.closed = 1
        if self.close_error is not None:
            raise self.close_error


class LoaderContractTests(unittest.TestCase):
    @staticmethod
    def _operational_evidence():
        from uuid import uuid4

        now = datetime.now(timezone.utc)
        run_ids = [str(uuid4()) for _ in ACTIVE_OPERATIONAL_UNITS]
        rows = [
            (
                run_id,
                source,
                scope,
                "completed",
                now - timedelta(minutes=10),
                now - timedelta(minutes=1),
                "3.0.0",
                1,
                "full",
            )
            for run_id, (source, scope) in zip(run_ids, sorted(ACTIVE_OPERATIONAL_UNITS))
        ]
        return run_ids, rows

    def test_operational_evidence_accepts_exact_five_fresh_units(self):
        run_ids, rows = self._operational_evidence()
        pg = FakePostgres()
        pg.collection_run_rows = rows

        coverage = _verify_operational_coverage(
            pg,
            contract_version=ACTIVE_OPERATIONAL_CONTRACT_VERSION,
            run_ids=run_ids,
        )

        self.assertEqual(coverage, ["complete", ACTIVE_OPERATIONAL_CONTRACT_VERSION, 5, 5, None, True])
        self.assertEqual(len(pg.calls), 1)
        self.assertIn("matchpoint_evidence.verify_operational_runs_v4", pg.calls[0][0])

    def test_loader_operational_units_match_versioned_seed(self):
        from pathlib import Path
        import csv

        repo_root = Path(__file__).resolve().parents[1]
        with (repo_root / "dbt" / "seeds" / "active_collection_units.csv").open(
            newline="", encoding="utf-8"
        ) as stream:
            rows = list(csv.DictReader(stream))
        seeded_units = {
            (row["source_name"], row["collection_scope"])
            for row in rows
        }
        self.assertEqual(seeded_units, ACTIVE_OPERATIONAL_UNITS)
        self.assertEqual(len(rows), 5)

    def test_operational_evidence_rejects_invalid_membership_and_freshness(self):
        from copy import deepcopy

        run_ids, rows = self._operational_evidence()
        invalid_cases = []
        invalid_cases.append((run_ids[:-1], rows, ACTIVE_OPERATIONAL_CONTRACT_VERSION))
        duplicate_ids = list(run_ids)
        duplicate_ids[-1] = duplicate_ids[0]
        invalid_cases.append((duplicate_ids, rows, ACTIVE_OPERATIONAL_CONTRACT_VERSION))
        invalid_cases.append((run_ids, rows[:-1], ACTIVE_OPERATIONAL_CONTRACT_VERSION))

        unexpected = deepcopy(rows)
        unexpected[0] = (*unexpected[0][:1], "unknown_source", "default", *unexpected[0][3:])
        invalid_cases.append((run_ids, unexpected, ACTIVE_OPERATIONAL_CONTRACT_VERSION))
        retired = deepcopy(rows)
        retired[0] = (*retired[0][:1], "bayt", "default", *retired[0][3:])
        invalid_cases.append((run_ids, retired, ACTIVE_OPERATIONAL_CONTRACT_VERSION))
        stale = deepcopy(rows)
        old = datetime.now(timezone.utc) - timedelta(hours=73)
        stale[0] = (*stale[0][:4], old, old + timedelta(minutes=1), *stale[0][6:])
        invalid_cases.append((run_ids, stale, ACTIVE_OPERATIONAL_CONTRACT_VERSION))
        invalid_status = deepcopy(rows)
        invalid_status[0] = (*invalid_status[0][:3], "partial", *invalid_status[0][4:])
        invalid_cases.append((run_ids, invalid_status, ACTIVE_OPERATIONAL_CONTRACT_VERSION))
        invalid_contract = deepcopy(rows)
        invalid_contract[0] = (*invalid_contract[0][:6], "2.0.0", *invalid_contract[0][7:])
        invalid_cases.append((run_ids, invalid_contract, ACTIVE_OPERATIONAL_CONTRACT_VERSION))
        invalid_hash = deepcopy(rows)
        invalid_hash[0] = (*invalid_hash[0][:7], 2, *invalid_hash[0][8:])
        invalid_cases.append((run_ids, invalid_hash, ACTIVE_OPERATIONAL_CONTRACT_VERSION))
        invalid_strategy = deepcopy(rows)
        invalid_strategy[0] = (*invalid_strategy[0][:8], "bounded")
        invalid_cases.append((run_ids, invalid_strategy, ACTIVE_OPERATIONAL_CONTRACT_VERSION))
        invalid_cases.append((run_ids, rows, "bayt-20261128-recovery-v1"))

        for case_ids, case_rows, version in invalid_cases:
            with self.subTest(version=version, row_count=len(case_rows)):
                pg = FakePostgres()
                pg.collection_run_rows = case_rows
                with self.assertRaises(ValueError):
                    _verify_operational_coverage(
                        pg,
                        contract_version=version,
                        run_ids=case_ids,
                    )

    @staticmethod
    def _release_artifacts(release):
        return {f"{table}__release_{release}" for table in GOLD_TABLES}

    @staticmethod
    def _seed_manifest(
        ch,
        release,
        owner="owner-a",
        status="validated",
        validated_tables=None,
        eligible=None,
        suffix=None,
    ):
        manifest = _candidate_manifest_name(release)
        ch.tables.add(manifest)
        ch.manifest_owner_tokens[manifest] = owner
        eligible = status == "validated" if eligible is None else eligible
        validated_tables = (
            list(GOLD_TABLES) if validated_tables is None and eligible else validated_tables or []
        )
        ch.manifest_metadata[manifest] = (
            release,
            owner,
            status,
            json.dumps(validated_tables, separators=(",", ":")),
            eligible,
            suffix or gold_loader._candidate_suffix(release),
        )

    @staticmethod
    def _assert_publication_lock_protocol(testcase, pg):
        acquisitions = [
            call for call in pg.calls
            if "pg_try_advisory_lock(" in call[0]
        ]
        ownership_checks = [
            call for call in pg.calls
            if "FROM pg_locks" in call[0]
        ]
        unlocks = [
            call for call in pg.calls
            if "pg_advisory_unlock(" in call[0]
        ]

        testcase.assertEqual(len(acquisitions), 1)
        testcase.assertGreaterEqual(len(ownership_checks), 1)
        testcase.assertEqual(len(unlocks), 1)
        for sql, params in ownership_checks:
            testcase.assertEqual(
                params,
                (
                    gold_loader.PUBLICATION_LOCK_NAME,
                    gold_loader.PUBLICATION_LOCK_NAME,
                ),
            )
            testcase.assertIn("locks.pid = pg_backend_pid()", sql)
            testcase.assertIn("locks.database = (", sql)
            testcase.assertIn("WHERE datname = current_database()", sql)
            testcase.assertIn("locks.mode = 'ExclusiveLock'", sql)
            testcase.assertIn("locks.granted", sql)
            testcase.assertIn(
                "locks.classid = ((hashtext(%s)::bigint >> 32) & 4294967295)",
                sql,
            )
            testcase.assertIn(
                "locks.objid = ((hashtext(%s)::bigint) & 4294967295)",
                sql,
            )
            testcase.assertIn("locks.objsubid = 1", sql)

    @staticmethod
    def _assert_connection_cleanup(testcase, pg):
        operations = [call[0] for call in pg.calls]
        testcase.assertEqual(operations.count("CLOSE"), 1)
        testcase.assertIn("ROLLBACK", operations)
        testcase.assertLess(operations.index("ROLLBACK"), operations.index("CLOSE"))
        testcase.assertEqual(
            sum("pg_advisory_unlock(" in operation for operation in operations),
            1,
        )
        testcase.assertEqual(pg.closed, 1)

    def test_healthy_postgres_session_without_required_lock_fails_closed(self):
        pg = FakePostgres()
        pg.lock_owned = False

        with self.assertRaises(PublicationSessionLostError):
            gold_loader._verify_postgres_session(
                pg,
                require_publication_lock=True,
            )

        self.assertFalse(any("pg_try_advisory_lock(" in sql for sql, _ in pg.calls))

    def test_publication_swaps_only_one_active_pointer(self):
        tables = set(GOLD_TABLES)
        tables.update(f"{table}__release_r1" for table in GOLD_TABLES)
        tables.add("__active_release")
        ch = FakeClickHouse(
            tables,
            pointer_values={"__active_release": [("r0",)]},
        )
        pg = FakePostgres()
        self._seed_manifest(ch, "r1")
        publish_release(
            ch,
            "acceptance",
            list(GOLD_TABLES),
            "__release_r1",
            "r1",
            pg=pg,
            owner_token="owner-a",
            validated_tables=list(GOLD_TABLES),
        )
        self.assertEqual(len([c for c in ch.commands if c.startswith("EXCHANGE TABLES")]), 1)
        self.assertIn("__active_release__r1", ch.tables)
        self._assert_publication_lock_protocol(self, pg)

    def test_publication_requires_explicit_owner_and_validation_evidence(self):
        tables = set(GOLD_TABLES)
        tables.update(f"{table}__release_r1" for table in GOLD_TABLES)
        tables.add("__active_release")
        ch = FakeClickHouse(
            tables,
            pointer_values={"__active_release": [("r0",)]},
        )
        pg = FakePostgres()
        self._seed_manifest(ch, "r1")

        with self.assertRaisesRegex(RuntimeError, "explicit candidate ownership"):
            publish_release(
                ch,
                "acceptance",
                list(GOLD_TABLES),
                "__release_r1",
                "r1",
                pg=pg,
                expected_active_release="r0",
            )

        self.assertFalse(any(command.startswith("EXCHANGE TABLES") for command in ch.commands))
        self.assertEqual(ch.pointer_values["__active_release"], [("r0",)])

    def test_publication_rejects_unvalidated_candidate(self):
        tables = set(GOLD_TABLES)
        tables.update(f"{table}__release_r1" for table in GOLD_TABLES)
        tables.add("__active_release")
        ch = FakeClickHouse(
            tables,
            pointer_values={"__active_release": [("r0",)]},
        )
        pg = FakePostgres()
        self._seed_manifest(ch, "r1", status="loading")

        with self.assertRaisesRegex(RuntimeError, "validation evidence"):
            publish_release(
                ch,
                "acceptance",
                list(GOLD_TABLES),
                "__release_r1",
                "r1",
                pg=pg,
                owner_token="owner-a",
                validated_tables=list(GOLD_TABLES),
                expected_active_release="r0",
            )

        self.assertFalse(any(command.startswith("EXCHANGE TABLES") for command in ch.commands))
        self.assertEqual(ch.pointer_values["__active_release"], [("r0",)])

    def test_publication_rejects_diagnostic_only_manifest(self):
        tables = set(GOLD_TABLES)
        tables.update(f"{table}__release_r1" for table in GOLD_TABLES)
        tables.add("__active_release")
        ch = FakeClickHouse(
            tables,
            pointer_values={"__active_release": [("r0",)]},
        )
        pg = FakePostgres()
        self._seed_manifest(ch, "r1", eligible=False, validated_tables=list(GOLD_TABLES))

        with self.assertRaisesRegex(RuntimeError, "diagnostic-only"):
            publish_release(
                ch,
                "acceptance",
                list(GOLD_TABLES),
                "__release_r1",
                "r1",
                pg=pg,
                owner_token="owner-a",
                validated_tables=list(GOLD_TABLES),
                expected_active_release="r0",
            )

        self.assertFalse(any(command.startswith("EXCHANGE TABLES") for command in ch.commands))
        self.assertEqual(ch.pointer_values["__active_release"], [("r0",)])

    def test_publication_rejects_partial_persisted_validation_set(self):
        tables = set(GOLD_TABLES)
        tables.update(f"{table}__release_r1" for table in GOLD_TABLES)
        tables.add("__active_release")
        ch = FakeClickHouse(
            tables,
            pointer_values={"__active_release": [("r0",)]},
        )
        pg = FakePostgres()
        self._seed_manifest(
            ch,
            "r1",
            validated_tables=["fct_opportunities"],
            eligible=True,
        )

        with self.assertRaisesRegex(RuntimeError, "complete Gold validation"):
            publish_release(
                ch,
                "acceptance",
                list(GOLD_TABLES),
                "__release_r1",
                "r1",
                pg=pg,
                owner_token="owner-a",
                validated_tables=list(GOLD_TABLES),
                expected_active_release="r0",
            )

        self.assertFalse(any(command.startswith("EXCHANGE TABLES") for command in ch.commands))
        self.assertEqual(ch.pointer_values["__active_release"], [("r0",)])

    def test_publication_rejects_mismatched_candidate_suffix(self):
        tables = set(GOLD_TABLES)
        tables.update(f"{table}__release_r1" for table in GOLD_TABLES)
        tables.add("__active_release")
        ch = FakeClickHouse(
            tables,
            pointer_values={"__active_release": [("r0",)]},
        )
        pg = FakePostgres()
        self._seed_manifest(ch, "r1")

        with self.assertRaisesRegex(RuntimeError, "candidate suffix"):
            publish_release(
                ch,
                "acceptance",
                list(GOLD_TABLES),
                "__release_wrong",
                "r1",
                pg=pg,
                owner_token="owner-a",
                validated_tables=list(GOLD_TABLES),
                expected_active_release="r0",
            )

        self.assertFalse(any(command.startswith("EXCHANGE TABLES") for command in ch.commands))
        self.assertEqual(ch.pointer_values["__active_release"], [("r0",)])

    def test_publication_rejects_manifest_for_different_release(self):
        tables = set(GOLD_TABLES)
        tables.update(f"{table}__release_r1" for table in GOLD_TABLES)
        tables.add("__active_release")
        ch = FakeClickHouse(
            tables,
            pointer_values={"__active_release": [("r0",)]},
        )
        pg = FakePostgres()
        manifest = _candidate_manifest_name("r1")
        self._seed_manifest(ch, "r1")
        ch.manifest_metadata[manifest] = (
            "r2",
            "owner-a",
            "validated",
            json.dumps(list(GOLD_TABLES), separators=(",", ":")),
            True,
            "__release_r1",
        )

        with self.assertRaisesRegex(RuntimeError, "ownership"):
            publish_release(
                ch,
                "acceptance",
                list(GOLD_TABLES),
                "__release_r1",
                "r1",
                pg=pg,
                owner_token="owner-a",
                validated_tables=list(GOLD_TABLES),
                expected_active_release="r0",
            )

        self.assertFalse(any(command.startswith("EXCHANGE TABLES") for command in ch.commands))
        self.assertEqual(ch.pointer_values["__active_release"], [("r0",)])

    def test_publication_keeps_initial_expected_release_when_pointer_changes(self):
        class PointerChangesAfterCapture(FakeClickHouse):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.active_pointer_reads = 0

            def query(self, sql, parameters=None):
                if "SELECT release_id" in sql and "__active_release" in sql:
                    self.active_pointer_reads += 1
                    if self.active_pointer_reads >= 2:
                        self.pointer_values["__active_release"] = [("r-newer",)]
                return super().query(sql, parameters)

        tables = set(GOLD_TABLES)
        tables.update(f"{table}__release_r1" for table in GOLD_TABLES)
        tables.add("__active_release")
        ch = PointerChangesAfterCapture(
            tables,
            pointer_values={"__active_release": [("r0",)]},
        )
        pg = FakePostgres()
        self._seed_manifest(ch, "r1")

        with self.assertRaisesRegex(RuntimeError, "stale publication"):
            publish_release(
                ch,
                "acceptance",
                list(GOLD_TABLES),
                "__release_r1",
                "r1",
                pg=pg,
                owner_token="owner-a",
                validated_tables=list(GOLD_TABLES),
            )

        self.assertFalse(any(command.startswith("EXCHANGE TABLES") for command in ch.commands))

    def test_load_preserves_captured_expected_release_through_validation(self):
        class LoadCursor(FakePostgres.Cursor):
            def fetchone(self):
                if self.owner.last_sql.lstrip().startswith("SELECT current_database()"):
                    return ("acceptance", "loader", "on")
                return super().fetchone()

            def fetchmany(self, _batch_size):
                return []

        class LoadPostgres(FakePostgres):
            def cursor(self, name=None):
                return LoadCursor(self)

        ch = FakeClickHouse(
            {"__active_release"},
            pointer_values={"__active_release": [("r0",)]},
        )
        pg = LoadPostgres()
        args = SimpleNamespace(
            release_id="r1",
            tables=None,
            expect_no_active_release=False,
            expected_active_release=None,
            no_publish=False,
            dry_run=False,
            batch_size=10,
        )
        captured_expected = []
        validation_events = []
        original_publish = gold_loader._publish_release_locked

        def capture_expected(*publish_args, **publish_kwargs):
            captured_expected.append(publish_args[6])
            return original_publish(*publish_args, **publish_kwargs)

        def create_candidate(_pg, fake_ch, statement):
            fake_ch.tables.add(statement.split("`.`")[-1].split("`")[0])

        def validate_during_lifecycle(_pg, _ch, _db, _schema, table, *_rest):
            validation_events.append(table)
            if len(validation_events) == 1:
                ch.pointer_values["__active_release"] = [("r-newer",)]
            return {"table": table, "rows": 0, "fingerprint": "test"}

        with (
            patch.object(gold_loader, "_connect", return_value=(pg, ch)),
            patch.object(gold_loader, "_schema", return_value="gold"),
            patch.object(
                gold_loader,
                "_columns",
                return_value=[("id", "integer", "int4", None, None)],
            ),
            patch.object(gold_loader, "_create_candidate_table", side_effect=create_candidate),
            patch.object(
                gold_loader,
                "validate_release",
                side_effect=validate_during_lifecycle,
            ),
            patch.object(gold_loader, "_publish_release_locked", side_effect=capture_expected),
        ):
            with self.assertRaisesRegex(RuntimeError, "stale publication"):
                load(args)

        self.assertEqual(captured_expected, ["r0"])
        self.assertTrue(validation_events)
        self.assertEqual(ch.pointer_values["__active_release"], [("r-newer",)])
        self.assertFalse(any(command.startswith("EXCHANGE TABLES") for command in ch.commands))
        self.assertEqual(pg.closed, 1)

    def test_load_allows_first_publication_when_active_pointer_is_absent(self):
        class LoadCursor(FakePostgres.Cursor):
            def fetchone(self):
                if self.owner.last_sql.lstrip().startswith("SELECT current_database()"):
                    return ("acceptance", "loader", "on")
                return super().fetchone()

            def fetchmany(self, _batch_size):
                return []

        class LoadPostgres(FakePostgres):
            def cursor(self, name=None):
                return LoadCursor(self)

        ch = FakeClickHouse(set())
        pg = LoadPostgres()
        args = SimpleNamespace(
            release_id="r1",
            tables=None,
            expect_no_active_release=True,
            expected_active_release=None,
            no_publish=False,
            dry_run=False,
            batch_size=10,
        )

        def create_candidate(_pg, fake_ch, statement):
            fake_ch.tables.add(statement.split("`.`")[-1].split("`")[0])

        with (
            patch.object(gold_loader, "_connect", return_value=(pg, ch)),
            patch.object(gold_loader, "_schema", return_value="gold"),
            patch.object(
                gold_loader,
                "_columns",
                return_value=[("id", "integer", "int4", None, None)],
            ),
            patch.object(gold_loader, "_create_candidate_table", side_effect=create_candidate),
            patch.object(
                gold_loader,
                "validate_release",
                side_effect=lambda _pg, _ch, _db, _schema, table, *_rest: {
                    "table": table,
                    "rows": 0,
                    "fingerprint": "test",
                },
            ),
        ):
            self.assertEqual(load(args), 0)

        self.assertTrue(any(command.startswith("RENAME TABLE") for command in ch.commands))
        self.assertEqual(pg.closed, 1)

    def test_partial_selection_is_allowed_only_for_diagnostic_workflows(self):
        self.assertEqual(
            validate_table_selection(["fct_opportunities"], allow_publication=False),
            ["fct_opportunities"],
        )
        with self.assertRaisesRegex(ValueError, "partial Gold table selections"):
            validate_table_selection(["fct_opportunities"], allow_publication=True)

    def test_active_release_id_collision_fails_without_mutation(self):
        ch = FakeClickHouse({"__active_release"}, pointer_rows=[("r1",)])
        pg = FakePostgres()

        with self.assertRaisesRegex(RuntimeError, "already the active"):
            assert_release_artifacts_available(
                ch,
                "acceptance",
                ["fct_opportunities"],
                "__release_r1",
                "r1",
                pg=pg,
            )

        self.assertEqual(ch.commands, [])

    def test_retained_release_id_collision_fails_without_mutation(self):
        ch = FakeClickHouse(
            {"__active_release__r1"},
            pointer_values={"__active_release__r1": [("r1",)]},
        )
        pg = FakePostgres()

        with self.assertRaisesRegex(RuntimeError, "already retained"):
            assert_release_artifacts_available(
                ch,
                "acceptance",
                ["fct_opportunities"],
                "__release_r1",
                "r1",
                pg=pg,
            )

        self.assertEqual(ch.commands, [])

    def test_duplicate_workflow_candidate_collision_fails_without_mutation(self):
        ch = FakeClickHouse({"fct_opportunities__release_r1"})
        pg = FakePostgres()

        with self.assertRaisesRegex(RuntimeError, "candidate table artifacts"):
            assert_release_artifacts_available(
                ch,
                "acceptance",
                ["fct_opportunities"],
                "__release_r1",
                "r1",
                pg=pg,
            )

        self.assertEqual(ch.commands, [])

    def test_duplicate_workflow_manifest_collision_fails_without_mutation(self):
        manifest = _candidate_manifest_name("r1")
        ch = FakeClickHouse({manifest})
        pg = FakePostgres()

        with self.assertRaisesRegex(RuntimeError, "candidate ownership metadata"):
            assert_release_artifacts_available(
                ch,
                "acceptance",
                ["fct_opportunities"],
                "__release_r1",
                "r1",
                pg=pg,
            )

        self.assertEqual(ch.commands, [])

    def test_candidate_cleanup_cannot_remove_unowned_or_retained_artifacts(self):
        ch = FakeClickHouse({
            "fct_opportunities__release_r1",
            "other__release_r1",
            "__active_release",
            "__active_release__previous",
        }, pointer_values={
            "__active_release": [("previous",)],
            "__active_release__previous": [("previous",)],
        })
        pg = FakePostgres()
        self._seed_manifest(ch, "r1")

        cleanup_candidate_artifacts(
            ch,
            "acceptance",
            {"fct_opportunities__release_r1"},
            pg=pg,
            release="r1",
            owner_token="owner-a",
        )

        self.assertNotIn("fct_opportunities__release_r1", ch.tables)
        self.assertIn("other__release_r1", ch.tables)
        self.assertIn("__active_release", ch.tables)
        self.assertIn("__active_release__previous", ch.tables)

    def test_candidate_cleanup_rejects_unrelated_artifact_even_with_matching_manifest(self):
        candidate = "fct_opportunities__release_r1"
        unrelated = "unrelated_table__release_r1"
        manifest = _candidate_manifest_name("r1")
        ch = FakeClickHouse(
            {candidate, unrelated, manifest, "__active_release"},
            pointer_values={"__active_release": [("r0",)]},
        )
        pg = FakePostgres()
        self._seed_manifest(ch, "r1")

        with self.assertRaisesRegex(RuntimeError, "not authorized"):
            cleanup_candidate_artifacts(
                ch,
                "acceptance",
                {unrelated},
                pg=pg,
                release="r1",
                owner_token="owner-a",
            )

        self.assertIn(candidate, ch.tables)
        self.assertIn(unrelated, ch.tables)
        self.assertIn(manifest, ch.tables)

    def test_cleanup_lock_loss_stops_before_destructive_action(self):
        class LossBeforeCleanup(FakePostgres):
            def __init__(self):
                super().__init__()
                self.lock_checks = 0

            class Cursor(FakePostgres.Cursor):
                def fetchone(self):
                    if "FROM pg_locks" in self.owner.last_sql:
                        self.owner.lock_checks += 1
                        if self.owner.lock_checks >= 2:
                            return None
                    return super().fetchone()

        candidate = "fct_opportunities__release_r1"
        ch = FakeClickHouse(
            {candidate, _candidate_manifest_name("r1"), "__active_release"},
            pointer_values={"__active_release": [("r0",)]},
        )
        self._seed_manifest(ch, "r1")
        pg = LossBeforeCleanup()

        with self.assertRaises(PublicationSessionLostError):
            cleanup_candidate_artifacts(
                ch,
                "acceptance",
                {candidate},
                pg=pg,
                release="r1",
                owner_token="owner-a",
            )

        self.assertIn(candidate, ch.tables)
        self.assertFalse(any(command.startswith("DROP TABLE") for command in ch.commands))

    def test_rollback_uses_the_shared_publication_lock(self):
        ch = FakeClickHouse(
            {"__active_release", "__active_release__r0"} | self._release_artifacts("r0"),
            pointer_rows=[("r1",)],
            pointer_values={"__active_release__r0": [("r0",)]},
        )
        pg = FakePostgres()
        rollback_release(ch, "acceptance", "r0", pg=pg)
        self.assertEqual(len([c for c in ch.commands if c.startswith("EXCHANGE TABLES")]), 1)
        self._assert_publication_lock_protocol(self, pg)

    def test_publication_session_loss_during_candidate_creation_cleans_only_owned_artifact(self):
        class LossyPostgres(FakePostgres):
            def __init__(self):
                super().__init__()
                self.session_checks = 0

            class Cursor(FakePostgres.Cursor):
                def execute(self, sql, params=None):
                    if sql == "SELECT 1":
                        self.owner.session_checks += 1
                        if self.owner.session_checks >= 2:
                            raise RuntimeError("session lost")
                    super().execute(sql, params)

        ch = FakeClickHouse({
            "other__release_r1",
            "__active_release",
            "__active_release__previous",
        })
        pg = LossyPostgres()
        owned = {"fct_opportunities__release_r1"}

        with self.assertRaisesRegex(RuntimeError, "session was lost"):
            _create_candidate_table(
                pg,
                ch,
                "CREATE TABLE `acceptance`.`fct_opportunities__release_r1` (x UInt8)",
            )

        with self.assertRaisesRegex(RuntimeError, "ownership manifest"):
            cleanup_candidate_artifacts(ch, "acceptance", owned)
        self.assertIn("fct_opportunities__release_r1", ch.tables)
        self.assertIn("other__release_r1", ch.tables)
        self.assertIn("__active_release", ch.tables)
        self.assertIn("__active_release__previous", ch.tables)

    def test_publication_session_loss_reconciles_only_verified_candidate_owner(self):
        release = "r1"
        manifest = _candidate_manifest_name(release)
        candidate = "fct_opportunities__release_r1"
        ch = FakeClickHouse({candidate, manifest})
        ch.manifest_owner_tokens[manifest] = "owner-a"
        self._seed_manifest(ch, release, owner="owner-a", status="loading")
        pg = FakePostgres()

        with patch.object(gold_loader, "_connect", return_value=(pg, ch)):
            _reconcile_orphaned_candidates(
                "acceptance",
                release,
                {candidate},
                "owner-a",
            )

        self.assertNotIn(candidate, ch.tables)
        self.assertNotIn(manifest, ch.tables)
        self.assertTrue(any("SELECT release_id, owner_token, status, validated_tables" in query for query in ch.queries))
        self._assert_publication_lock_protocol(self, pg)
        self._assert_connection_cleanup(self, pg)

    def test_publication_session_loss_preserves_unverified_candidate(self):
        release = "r1"
        manifest = _candidate_manifest_name(release)
        candidate = "fct_opportunities__release_r1"
        ch = FakeClickHouse({candidate, manifest})
        ch.manifest_owner_tokens[manifest] = "owner-a"
        self._seed_manifest(ch, release, owner="owner-a", status="loading")
        pg = FakePostgres()

        with patch.object(gold_loader, "_connect", return_value=(pg, ch)):
            with self.assertRaisesRegex(RuntimeError, "ownership could not be verified"):
                _reconcile_orphaned_candidates(
                    "acceptance",
                    release,
                    {candidate},
                    "owner-b",
                )

        self.assertIn(candidate, ch.tables)
        self.assertIn(manifest, ch.tables)
        self._assert_publication_lock_protocol(self, pg)
        self._assert_connection_cleanup(self, pg)

    def test_publication_session_loss_preserves_candidate_already_published(self):
        release = "r1"
        manifest = _candidate_manifest_name(release)
        candidate = "fct_opportunities__release_r1"
        ch = FakeClickHouse({candidate, manifest, "__active_release"}, pointer_rows=[(release,)])
        ch.manifest_owner_tokens[manifest] = "owner-a"
        self._seed_manifest(ch, release, owner="owner-a", status="loading")
        pg = FakePostgres()

        with patch.object(gold_loader, "_connect", return_value=(pg, ch)):
            _reconcile_orphaned_candidates(
                "acceptance",
                release,
                {candidate},
                "owner-a",
            )

        self.assertIn(candidate, ch.tables)
        self.assertIn(manifest, ch.tables)
        self._assert_publication_lock_protocol(self, pg)
        self._assert_connection_cleanup(self, pg)

    def test_publication_session_loss_preserves_candidate_for_retained_release(self):
        release = "r1"
        manifest = _candidate_manifest_name(release)
        candidate = "fct_opportunities__release_r1"
        retained = "__active_release__r1"
        ch = FakeClickHouse(
            {candidate, manifest, retained},
            pointer_values={retained: [(release,)]},
        )
        ch.manifest_owner_tokens[manifest] = "owner-a"
        self._seed_manifest(ch, release, owner="owner-a", status="loading")
        pg = FakePostgres()

        with patch.object(gold_loader, "_connect", return_value=(pg, ch)):
            _reconcile_orphaned_candidates(
                "acceptance",
                release,
                {candidate},
                "owner-a",
            )

        self.assertIn(candidate, ch.tables)
        self.assertIn(manifest, ch.tables)
        self._assert_publication_lock_protocol(self, pg)
        self._assert_connection_cleanup(self, pg)

    def test_retained_release_collision_uses_stored_id_not_pointer_name(self):
        retained = "__active_release__previous_name"
        ch = FakeClickHouse(
            {retained},
            pointer_values={retained: [("r1",)]},
        )
        pg = FakePostgres()

        with self.assertRaisesRegex(RuntimeError, "already retained"):
            assert_release_artifacts_available(
                ch,
                "acceptance",
                ["fct_opportunities"],
                "__release_r1",
                "r1",
                pg=pg,
            )

        self.assertEqual(ch.commands, [])

    def test_rollback_uses_stored_release_id_for_retained_pointer(self):
        retained = "__active_release__previous_name"
        ch = FakeClickHouse(
            {"__active_release", retained} | self._release_artifacts("r1"),
            pointer_rows=[("r2",)],
            pointer_values={retained: [("r1",)]},
        )
        pg = FakePostgres()

        rollback_release(ch, "acceptance", "r1", pg=pg)

        self.assertTrue(any(command.startswith("EXCHANGE TABLES") for command in ch.commands))

    def test_rollback_lock_loss_after_retained_resolution_blocks_exchange(self):
        class LossAfterRetainedResolution(FakePostgres):
            def __init__(self):
                super().__init__()
                self.lock_checks = 0

            class Cursor(FakePostgres.Cursor):
                def fetchone(self):
                    if "FROM pg_locks" in self.owner.last_sql:
                        self.owner.lock_checks += 1
                        if self.owner.lock_checks >= 3:
                            return None
                    return super().fetchone()

        retained = "__active_release__previous_name"
        ch = FakeClickHouse(
            {"__active_release", retained} | self._release_artifacts("r1"),
            pointer_rows=[("r2",)],
            pointer_values={retained: [("r1",)]},
        )
        pg = LossAfterRetainedResolution()

        with self.assertRaises(PublicationSessionLostError):
            rollback_release(ch, "acceptance", "r1", pg=pg)

        self.assertFalse(any(command.startswith("EXCHANGE TABLES") for command in ch.commands))

    def test_rollback_rejects_missing_gold_artifact_without_exchange(self):
        retained = "__active_release__previous_name"
        artifacts = self._release_artifacts("r1")
        artifacts.remove("fct_opportunities__release_r1")
        ch = FakeClickHouse(
            {"__active_release", retained} | artifacts,
            pointer_rows=[("r2",)],
            pointer_values={retained: [("r1",)]},
        )
        pg = FakePostgres()

        with self.assertRaisesRegex(RuntimeError, "rollback release table is missing"):
            rollback_release(ch, "acceptance", "r1", pg=pg, expected_active_release="r2")

        self.assertFalse(any(command.startswith("EXCHANGE TABLES") for command in ch.commands))

    def test_rollback_rejects_unpublished_retained_pointer_without_exchange(self):
        retained = "__active_release__previous_name"
        ch = FakeClickHouse(
            {"__active_release", retained} | self._release_artifacts("r1"),
            pointer_rows=[("r2",)],
            pointer_values={retained: [("r1", len(GOLD_TABLES), "loading")]},
        )
        pg = FakePostgres()

        with self.assertRaisesRegex(RuntimeError, "incomplete or not published"):
            rollback_release(ch, "acceptance", "r1", pg=pg, expected_active_release="r2")

        self.assertFalse(any(command.startswith("EXCHANGE TABLES") for command in ch.commands))

    def test_rollback_rechecks_active_pointer_after_retained_resolution(self):
        retained = "__active_release__previous_name"
        ch = FakeClickHouse(
            {"__active_release", retained} | self._release_artifacts("r1"),
            pointer_rows=[("r2",)],
            pointer_values={retained: [("r1",)]},
        )
        pg = FakePostgres()

        def resolve_then_change(_ch, _database, _release):
            ch.pointer_values["__active_release"] = [("r-newer",)]
            return retained

        with patch.object(
            gold_loader,
            "_retained_pointer_for_release",
            side_effect=resolve_then_change,
        ):
            with self.assertRaisesRegex(RuntimeError, "stale publication"):
                rollback_release(
                    ch,
                    "acceptance",
                    "r1",
                    pg=pg,
                    expected_active_release="r2",
                )

        self.assertFalse(any(command.startswith("EXCHANGE TABLES") for command in ch.commands))

    def test_duplicate_direct_publication_rejects_active_release_without_exchange(self):
        release = "r1"
        ch = FakeClickHouse(
            {"__active_release"} | self._release_artifacts(release),
            pointer_values={"__active_release": [(release,)]},
        )
        self._seed_manifest(ch, release)
        pg = FakePostgres()

        with self.assertRaisesRegex(RuntimeError, "already the active"):
            publish_release(
                ch,
                "acceptance",
                list(GOLD_TABLES),
                "__release_r1",
                release,
                pg=pg,
                owner_token="owner-a",
                validated_tables=list(GOLD_TABLES),
                expected_active_release=release,
            )

        self.assertFalse(any(command.startswith("EXCHANGE TABLES") for command in ch.commands))

    def test_cleanup_error_does_not_mask_original_session_loss(self):
        original = PublicationSessionLostError("original session loss")

        with patch.object(
            gold_loader,
            "_reconcile_orphaned_candidates",
            side_effect=RuntimeError("cleanup failed"),
        ) as reconcile:
            with self.assertRaisesRegex(PublicationSessionLostError, "original session loss"):
                _run_failure_cleanup_preserving_original(
                    lambda: reconcile("acceptance", "r1", set(), "owner-a"),
                    original,
                    "reconciliation failed",
                )

        reconcile.assert_called_once()

    def test_reconciliation_attempts_close_when_rollback_fails(self):
        release = "r1"
        manifest = _candidate_manifest_name(release)
        candidate = "fct_opportunities__release_r1"
        ch = FakeClickHouse({candidate, manifest})
        self._seed_manifest(ch, release, owner="owner-a", status="loading")
        pg = FakePostgres()
        pg.rollback_error = RuntimeError("rollback cleanup failed")
        pg.close_error = RuntimeError("close cleanup failed")

        with patch.object(gold_loader, "_connect", return_value=(pg, ch)):
            with self.assertRaisesRegex(RuntimeError, "ownership could not be verified"):
                _reconcile_orphaned_candidates(
                    "acceptance",
                    release,
                    {candidate},
                    "owner-b",
                )

        self._assert_publication_lock_protocol(self, pg)
        self._assert_connection_cleanup(self, pg)

    def test_reconciliation_attempts_close_when_unlock_fails(self):
        release = "r1"
        manifest = _candidate_manifest_name(release)
        candidate = "fct_opportunities__release_r1"
        ch = FakeClickHouse({candidate, manifest})
        self._seed_manifest(ch, release, owner="owner-a", status="loading")
        pg = FakePostgres()
        pg.unlock_error = RuntimeError("unlock cleanup failed")

        with patch.object(gold_loader, "_connect", return_value=(pg, ch)):
            with self.assertRaisesRegex(RuntimeError, "ownership could not be verified"):
                _reconcile_orphaned_candidates(
                    "acceptance",
                    release,
                    {candidate},
                    "owner-b",
                )

        self._assert_publication_lock_protocol(self, pg)
        self._assert_connection_cleanup(self, pg)

    def test_expected_active_release_rejects_stale_worker_without_pointer_change(self):
        ch = FakeClickHouse({"__active_release"}, pointer_rows=[("r2",)])

        with self.assertRaisesRegex(RuntimeError, "stale publication"):
            assert_expected_active_release(ch, "acceptance", "r1")

        self.assertEqual(ch.commands, [])

    def test_expected_active_release_accepts_matching_release(self):
        ch = FakeClickHouse({"__active_release"}, pointer_rows=[("r1",)])

        assert_expected_active_release(ch, "acceptance", "r1")

    def test_incomplete_active_pointer_metadata_fails_closed(self):
        ch = FakeClickHouse(
            {"__active_release"},
            pointer_values={"__active_release": [("r1", len(GOLD_TABLES) - 1, "published")]},
        )

        with self.assertRaisesRegex(RuntimeError, "refusing stale publication"):
            assert_expected_active_release(ch, "acceptance", "r1")

    def test_unpublished_active_pointer_fails_closed(self):
        ch = FakeClickHouse(
            {"__active_release"},
            pointer_values={"__active_release": [("r1", len(GOLD_TABLES), "loading")]},
        )

        with self.assertRaisesRegex(RuntimeError, "refusing stale publication"):
            assert_expected_active_release(ch, "acceptance", "r1")

    def test_expected_absent_release_rejects_empty_existing_pointer(self):
        ch = FakeClickHouse(
            {"__active_release"},
            pointer_values={"__active_release": []},
        )

        with self.assertRaisesRegex(RuntimeError, "refusing stale publication"):
            assert_expected_active_release(ch, "acceptance", None)

    def test_expected_absent_release_rejects_malformed_existing_pointer(self):
        ch = FakeClickHouse(
            {"__active_release"},
            pointer_values={"__active_release": [(None,)]},
        )

        with self.assertRaisesRegex(RuntimeError, "refusing stale publication"):
            assert_expected_active_release(ch, "acceptance", None)

    def test_existing_pointer_with_multiple_rows_is_not_absent(self):
        ch = FakeClickHouse(
            {"__active_release"},
            pointer_values={"__active_release": [("r1",), ("r2",)]},
        )

        with self.assertRaisesRegex(RuntimeError, "refusing stale publication"):
            assert_expected_active_release(ch, "acceptance", None)

    def test_unreadable_pointer_metadata_fails_closed(self):
        class UnreadableClickHouse(FakeClickHouse):
            def query(self, sql, parameters=None):
                if "SELECT release_id" in sql:
                    raise RuntimeError("pointer read failed")
                return super().query(sql, parameters)

        ch = UnreadableClickHouse({"__active_release"})

        with self.assertRaisesRegex(RuntimeError, "refusing stale publication"):
            assert_expected_active_release(ch, "acceptance", None)

    def test_first_publication_requires_pointer_absence(self):
        ch = FakeClickHouse(set())

        assert_expected_active_release(ch, "acceptance", None)

        ch.tables.add("__active_release")
        ch.pointer_rows = [("r1",)]
        with self.assertRaisesRegex(RuntimeError, "stale publication"):
            assert_expected_active_release(ch, "acceptance", None)

    def test_analytical_order_key_is_distinct_from_business_key(self):
        columns = build_columns([
            ("opportunity_id", "uuid", "uuid", None, None),
            ("effective_status", "text", "text", None, None),
            ("opportunity_type", "text", "text", None, None),
            ("primary_source_name", "text", "text", None, None),
            ("published_date_key", "integer", "int4", None, None),
        ], "fct_opportunities")
        sql = ddl("acceptance", "fct_opportunities__release_r1", columns)
        self.assertIn("ORDER BY (`effective_status`, `opportunity_type`, `primary_source_name`, coalesce(published_date_key, 0), `opportunity_id`)", sql)
        self.assertIn("SETTINGS allow_nullable_key = 1", sql)

    def test_json_null_is_not_empty_array(self):
        self.assertIsNone(json_value(None))
        self.assertEqual(json_value([]), "[]")
        self.assertEqual(json.loads(json_value({"Ù…Ø¯ÙŠÙ†Ø©": "Ø§Ù„Ù‚Ø§Ù‡Ø±Ø©"})), {"Ù…Ø¯ÙŠÙ†Ø©": "Ø§Ù„Ù‚Ø§Ù‡Ø±Ø©"})

    def test_json_fingerprint_is_unicode_and_order_stable(self):
        self.assertEqual(row_fingerprint(["Ø§Ù„Ù‚Ø§Ù‡Ø±Ø©", Decimal("1.20")]),
                         row_fingerprint(["Ø§Ù„Ù‚Ø§Ù‡Ø±Ø©", Decimal("1.20")]))

    def test_decimal_fingerprint_is_scale_independent_and_exact(self):
        self.assertEqual(row_fingerprint([Decimal("2")]), row_fingerprint([Decimal("2.00")]))
        self.assertEqual(row_fingerprint([Decimal("5166")]),
                         row_fingerprint([Decimal("5166.000000000000000000")]))
        self.assertEqual(row_fingerprint([Decimal("0")]), row_fingerprint([Decimal("-0.0000")]))
        self.assertEqual(row_fingerprint([Decimal("-2")]), row_fingerprint([Decimal("-2.00")]))
        self.assertNotEqual(row_fingerprint([Decimal("2.01")]), row_fingerprint([Decimal("2.02")]))
        exact = Decimal("123456789012345678901234567890.12345678901234567890")
        self.assertEqual(row_fingerprint([exact]), row_fingerprint([Decimal(str(exact))]))

    def test_type_mapping_preserves_nullable_json_and_numeric_precision(self):
        self.assertEqual(type_for("jsonb", "jsonb", None, None), "String")
        self.assertEqual(type_for("numeric", "numeric", 14, 2), "Decimal(14, 2)")
        columns = build_columns([
            ("opportunity_id", "uuid", "uuid", None, None),
            ("description", "jsonb", "jsonb", None, None),
        ], "fct_opportunities")
        self.assertEqual(columns[0].ch_type, "UUID")
        self.assertEqual(columns[1].ch_type, "Nullable(String)")

    def test_unconstrained_numeric_uses_contract_scale(self):
        columns = build_columns([
            ("run_duration_seconds", "numeric", "numeric", None, None),
            ("invalid_record_rate", "numeric", "numeric", None, None),
        ], "fct_collection_runs")
        self.assertEqual(columns[0].ch_type, "Nullable(Decimal(12, 2))")
        self.assertEqual(columns[1].ch_type, "Nullable(Decimal(6, 4))")

    def test_scalar_conversion(self):
        self.assertEqual(convert("2026-01-01", "text", "text", "x"), "2026-01-01")
        self.assertEqual(convert(Decimal("12.30"), "numeric", "numeric", "x"), Decimal("12.30"))
        self.assertEqual(convert(date(2026, 1, 1), "date", "date", "x"), date(2026, 1, 1))
        timestamp = convert(datetime(2026, 1, 1, 12, 34, 56, 123456, tzinfo=timezone.utc),
                            "timestamp with time zone", "timestamptz", "x")
        self.assertEqual(timestamp.tzinfo, timezone.utc)
        self.assertEqual(timestamp.microsecond, 123456)

    def test_timestamp_mapping_preserves_postgres_microseconds(self):
        self.assertEqual(type_for("timestamp with time zone", "timestamptz", None, None),
                         "DateTime64(6, 'UTC')")
        source = datetime(2026, 11, 28, 6, 32, 40, 38929, tzinfo=timezone.utc)
        round_trip = convert(source, "timestamp with time zone", "timestamptz", "earliest_seen_at")
        self.assertEqual(round_trip, source)
        self.assertEqual(row_fingerprint([round_trip]), row_fingerprint([source]))

    def test_timestamp_fingerprint_normalizes_clickhouse_naive_utc(self):
        aware = datetime(2026, 11, 28, 6, 32, 40, 38929, tzinfo=timezone.utc)
        naive = aware.replace(tzinfo=None)
        self.assertEqual(row_fingerprint([aware]), row_fingerprint([naive]))


    def test_pointer_persists_historical_coverage(self):
        tables = set(GOLD_TABLES)
        tables.update((f'{table}__release_r1' for table in GOLD_TABLES))
        tables.add('__active_release')
        ch = FakeClickHouse(tables, pointer_values={'__active_release': [('r0',)]})
        pg = FakePostgres()
        self._seed_manifest(ch, 'r1')
        with patch.object(gold_loader, '_verify_recovery_coverage', return_value={'coverage_status': 'historical_partial', 'historical_recovery_policy': 'bayt-20261128-recovery-v1', 'fresh_collection_units': 8, 'expected_collection_units': 9, 'historical_listing_count': 5133, 'all_sources_complete': False}) as validator:
            publish_release(ch, 'acceptance', list(GOLD_TABLES), '__release_r1', 'r1', pg=pg, owner_token='owner-a', validated_tables=list(GOLD_TABLES), historical_recovery_policy='bayt-20261128-recovery-v1', fresh_run_ids=['00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000008'])
        validator.assert_called_once_with(pg, policy_id='bayt-20261128-recovery-v1', fresh_run_ids=['00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000008'])
        self.assertEqual(len([c for c in ch.commands if c.startswith('EXCHANGE TABLES')]), 1)
        self.assertIn('__active_release__r1', ch.tables)
        self._assert_publication_lock_protocol(self, pg)
        coverage_columns = ['coverage_status', 'historical_recovery_policy', 'fresh_collection_units', 'expected_collection_units', 'historical_listing_count', 'all_sources_complete', 'operational_contract_version', 'operational_collection_units']
        pointer_inserts = [entry for entry in ch.inserts if 'coverage_status' in entry[2]]
        self.assertEqual(len(pointer_inserts), 1)
        _, rows, columns, _ = pointer_inserts[0]
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), len(columns))
        self.assertEqual(columns[:4], ['release_id', 'published_at', 'table_count', 'status'])
        self.assertEqual(columns[4:], coverage_columns)
        actual = [rows[0][columns.index(c)] for c in coverage_columns]
        self.assertEqual(actual, ['historical_partial', 'bayt-20261128-recovery-v1', 8, 9, 5133, False, '', None])

    def test_operational_publication_persists_version_and_exact_unit_count(self):
        run_ids, rows = self._operational_evidence()
        tables = set(GOLD_TABLES)
        tables.update(f'{table}__release_r1' for table in GOLD_TABLES)
        tables.add('__active_release')
        ch = FakeClickHouse(tables, pointer_values={'__active_release': [('r0',)]})
        pg = FakePostgres()
        pg.collection_run_rows = rows
        self._seed_manifest(ch, 'r1')

        publish_release(
            ch,
            'acceptance',
            list(GOLD_TABLES),
            '__release_r1',
            'r1',
            pg=pg,
            owner_token='owner-a',
            validated_tables=list(GOLD_TABLES),
            expected_active_release='r0',
            operational_contract_version=ACTIVE_OPERATIONAL_CONTRACT_VERSION,
            operational_run_ids=run_ids,
        )

        self.assertEqual(len([c for c in ch.commands if c.startswith('EXCHANGE TABLES')]), 1)
        self.assertIn('__active_release__r1', ch.tables)
        self.assertEqual(ch.pointer_values['__active_release'], [('r1',)])
        pointer = next(entry for entry in ch.inserts if 'operational_contract_version' in entry[2])
        _, rows, columns, _ = pointer
        values = rows[0]
        self.assertEqual(values[columns.index('operational_contract_version')], ACTIVE_OPERATIONAL_CONTRACT_VERSION)
        self.assertEqual(values[columns.index('operational_collection_units')], 5)
        self._assert_publication_lock_protocol(self, pg)

    def test_operational_publication_lock_loss_after_validation_prevents_pointer_mutation(self):
        import copy

        run_ids, _ = self._operational_evidence()
        tables = set(GOLD_TABLES)
        tables.update(f'{table}__release_r1' for table in GOLD_TABLES)
        tables.add('__active_release')
        ch = FakeClickHouse(tables, pointer_values={'__active_release': [('r0',)]})
        pg = FakePostgres()
        self._seed_manifest(ch, 'r1')
        before_commands = list(ch.commands)
        before_inserts = list(ch.inserts)
        before_pointers = copy.deepcopy(ch.pointer_values)
        validated = []
        original_guard = gold_loader._verify_postgres_session

        def validate(*args, **kwargs):
            validated.append(True)

        def guard(*args, **kwargs):
            if validated:
                raise PublicationSessionLostError('synthetic publication lock loss')
            return original_guard(*args, **kwargs)

        with patch.object(gold_loader, '_verify_operational_coverage', side_effect=validate), patch.object(gold_loader, '_verify_postgres_session', side_effect=guard):
            with self.assertRaises(PublicationSessionLostError):
                publish_release(
                    ch,
                    'acceptance',
                    list(GOLD_TABLES),
                    '__release_r1',
                    'r1',
                    pg=pg,
                    owner_token='owner-a',
                    validated_tables=list(GOLD_TABLES),
                    expected_active_release='r0',
                    operational_contract_version=ACTIVE_OPERATIONAL_CONTRACT_VERSION,
                    operational_run_ids=run_ids,
                )

        self.assertEqual(validated, [True])
        self.assertEqual(ch.commands, before_commands)
        self.assertEqual(ch.inserts, before_inserts)
        self.assertEqual(ch.pointer_values, before_pointers)

    def test_stale_operational_evidence_fails_before_pointer_mutation(self):
        import copy

        run_ids, rows = self._operational_evidence()
        stale_started = datetime.now(timezone.utc) - timedelta(hours=73)
        rows[0] = (
            *rows[0][:4],
            stale_started,
            stale_started + timedelta(minutes=1),
            *rows[0][6:],
        )
        tables = set(GOLD_TABLES)
        tables.update(f'{table}__release_r1' for table in GOLD_TABLES)
        tables.add('__active_release')
        ch = FakeClickHouse(tables, pointer_values={'__active_release': [('r0',)]})
        pg = FakePostgres()
        pg.collection_run_rows = rows
        self._seed_manifest(ch, 'r1')
        before_commands = list(ch.commands)
        before_inserts = list(ch.inserts)
        before_pointers = copy.deepcopy(ch.pointer_values)

        with self.assertRaises(ValueError):
            publish_release(
                ch,
                'acceptance',
                list(GOLD_TABLES),
                '__release_r1',
                'r1',
                pg=pg,
                owner_token='owner-a',
                validated_tables=list(GOLD_TABLES),
                expected_active_release='r0',
                operational_contract_version=ACTIVE_OPERATIONAL_CONTRACT_VERSION,
                operational_run_ids=run_ids,
            )

        self.assertEqual(ch.commands, before_commands)
        self.assertEqual(ch.inserts, before_inserts)
        self.assertEqual(ch.pointer_values, before_pointers)

    def test_pointer_preserves_unknown_coverage(self):
        tables = set(GOLD_TABLES)
        tables.update((f'{table}__release_r1' for table in GOLD_TABLES))
        tables.add('__active_release')
        ch = FakeClickHouse(tables, pointer_values={'__active_release': [('r0',)]})
        pg = FakePostgres()
        self._seed_manifest(ch, 'r1')
        publish_release(ch, 'acceptance', list(GOLD_TABLES), '__release_r1', 'r1', pg=pg, owner_token='owner-a', validated_tables=list(GOLD_TABLES))
        self.assertEqual(len([c for c in ch.commands if c.startswith('EXCHANGE TABLES')]), 1)
        self.assertIn('__active_release__r1', ch.tables)
        self._assert_publication_lock_protocol(self, pg)
        coverage_columns = ['coverage_status', 'historical_recovery_policy', 'fresh_collection_units', 'expected_collection_units', 'historical_listing_count', 'all_sources_complete', 'operational_contract_version', 'operational_collection_units']
        pointer_inserts = [entry for entry in ch.inserts if 'coverage_status' in entry[2]]
        self.assertEqual(len(pointer_inserts), 1)
        _, rows, columns, _ = pointer_inserts[0]
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), len(columns))
        self.assertEqual(columns[:4], ['release_id', 'published_at', 'table_count', 'status'])
        self.assertEqual(columns[4:], coverage_columns)
        actual = [rows[0][columns.index(c)] for c in coverage_columns]
        self.assertEqual(actual, ['unknown', '', None, None, None, None, '', None])

    def test_pointer_rejects_unapproved_coverage_policy(self):
        import copy
        tables = set(GOLD_TABLES)
        tables.update((f'{table}__release_r1' for table in GOLD_TABLES))
        tables.add('__active_release')
        ch = FakeClickHouse(tables, pointer_values={'__active_release': [('r0',)]})
        pg = FakePostgres()
        self._seed_manifest(ch, 'r1')
        before_commands = list(ch.commands)
        before_inserts = list(ch.inserts)
        before_pointers = copy.deepcopy(ch.pointer_values)
        with self.assertRaises(ValueError):
            publish_release(ch, 'acceptance', list(GOLD_TABLES), '__release_r1', 'r1', pg=pg, owner_token='owner-a', validated_tables=list(GOLD_TABLES), historical_recovery_policy='synthetic-unapproved-policy')
        self.assertEqual(ch.commands, before_commands)
        self.assertEqual(ch.inserts, before_inserts)
        self.assertEqual(ch.pointer_values, before_pointers)

    def test_historical_publication_requires_fresh_evidence(self):
        import copy
        tables = set(GOLD_TABLES)
        tables.update((f'{table}__release_r1' for table in GOLD_TABLES))
        tables.add('__active_release')
        ch = FakeClickHouse(tables, pointer_values={'__active_release': [('r0',)]})
        pg = FakePostgres()
        self._seed_manifest(ch, 'r1')
        before_commands = list(ch.commands)
        before_inserts = list(ch.inserts)
        before_pointers = copy.deepcopy(ch.pointer_values)
        with self.assertRaises(ValueError):
            publish_release(ch, 'acceptance', list(GOLD_TABLES), '__release_r1', 'r1', pg=pg, owner_token='owner-a', validated_tables=list(GOLD_TABLES), historical_recovery_policy='bayt-20261128-recovery-v1')
        self.assertEqual(ch.commands, before_commands)
        self.assertEqual(ch.inserts, before_inserts)
        self.assertEqual(ch.pointer_values, before_pointers)

    def test_historical_publication_rejects_failed_validation(self):
        import copy
        tables = set(GOLD_TABLES)
        tables.update((f'{table}__release_r1' for table in GOLD_TABLES))
        tables.add('__active_release')
        ch = FakeClickHouse(tables, pointer_values={'__active_release': [('r0',)]})
        pg = FakePostgres()
        self._seed_manifest(ch, 'r1')
        before_commands = list(ch.commands)
        before_inserts = list(ch.inserts)
        before_pointers = copy.deepcopy(ch.pointer_values)
        with patch.object(gold_loader, '_verify_recovery_coverage', side_effect=ValueError('synthetic invalid evidence')):
            with self.assertRaisesRegex(ValueError, 'synthetic invalid evidence'):
                publish_release(ch, 'acceptance', list(GOLD_TABLES), '__release_r1', 'r1', pg=pg, owner_token='owner-a', validated_tables=list(GOLD_TABLES), historical_recovery_policy='bayt-20261128-recovery-v1', fresh_run_ids=['00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000008'])
        self.assertEqual(ch.commands, before_commands)
        self.assertEqual(ch.inserts, before_inserts)
        self.assertEqual(ch.pointer_values, before_pointers)

    def test_historical_publication_rejects_lock_loss_after_validation(self):
        import copy
        tables = set(GOLD_TABLES)
        tables.update((f'{table}__release_r1' for table in GOLD_TABLES))
        tables.add('__active_release')
        ch = FakeClickHouse(tables, pointer_values={'__active_release': [('r0',)]})
        pg = FakePostgres()
        self._seed_manifest(ch, 'r1')
        before_commands = list(ch.commands)
        before_inserts = list(ch.inserts)
        before_pointers = copy.deepcopy(ch.pointer_values)
        validated = []
        original_guard = gold_loader._verify_postgres_session

        def validate_then_mark(*args, **kwargs):
            validated.append(True)
            return {'coverage_status': 'historical_partial', 'historical_recovery_policy': 'bayt-20261128-recovery-v1', 'fresh_collection_units': 8, 'expected_collection_units': 9, 'historical_listing_count': 5133, 'all_sources_complete': False}

        def guard(*args, **kwargs):
            if validated:
                raise RuntimeError('synthetic publication lock loss')
            return original_guard(*args, **kwargs)
        with patch.object(gold_loader, '_verify_recovery_coverage', side_effect=validate_then_mark), patch.object(gold_loader, '_verify_postgres_session', side_effect=guard):
            with self.assertRaisesRegex(RuntimeError, 'synthetic publication lock loss'):
                publish_release(ch, 'acceptance', list(GOLD_TABLES), '__release_r1', 'r1', pg=pg, owner_token='owner-a', validated_tables=list(GOLD_TABLES), historical_recovery_policy='bayt-20261128-recovery-v1', fresh_run_ids=['00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000008'])
        self.assertEqual(validated, [True])
        self.assertEqual(ch.commands, before_commands)
        self.assertEqual(ch.inserts, before_inserts)
        self.assertEqual(ch.pointer_values, before_pointers)

    def test_fresh_evidence_without_policy_is_rejected(self):
        import copy
        tables = set(GOLD_TABLES)
        tables.update((f'{table}__release_r1' for table in GOLD_TABLES))
        tables.add('__active_release')
        ch = FakeClickHouse(tables, pointer_values={'__active_release': [('r0',)]})
        pg = FakePostgres()
        self._seed_manifest(ch, 'r1')
        before_commands = list(ch.commands)
        before_inserts = list(ch.inserts)
        before_pointers = copy.deepcopy(ch.pointer_values)
        with self.assertRaises(ValueError):
            publish_release(ch, 'acceptance', list(GOLD_TABLES), '__release_r1', 'r1', pg=pg, owner_token='owner-a', validated_tables=list(GOLD_TABLES), fresh_run_ids=['00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000008'])
        self.assertEqual(ch.commands, before_commands)
        self.assertEqual(ch.inserts, before_inserts)
        self.assertEqual(ch.pointer_values, before_pointers)


if __name__ == "__main__":
    unittest.main()
