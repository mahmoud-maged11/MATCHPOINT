"""Live non-destructive recovery after partial serving provisioning."""

import os
import logging
from uuid import uuid4

import gold_loader as loader
import serving_views as serving
import provision_serving_views as provisioning

logging.disable(logging.CRITICAL)


class ControlledProvisionFailure(RuntimeError):
    pass


class FaultClient:
    def __init__(self, client):
        self.client = client
        self.created_views = 0

    def __getattr__(self, name):
        return getattr(self.client, name)

    def command(self, sql, *args, **kwargs):
        is_view = sql.lstrip().upper().startswith("CREATE VIEW ")

        if is_view and self.created_views == 3:
            raise ControlledProvisionFailure(
                "Controlled failure before fourth view"
            )

        result = self.client.command(sql, *args, **kwargs)

        if is_view:
            self.created_views += 1

        return result


def main():
    source = os.environ["CH_DATABASE"]
    release = os.environ["ACCEPTANCE_RELEASE"]
    accepted = os.environ["SERVING_DATABASE"]

    assert os.environ["MATCHPOINT_ENVIRONMENT"] == "acceptance"
    assert os.environ["PG_DATABASE"] == "mp_ws03_p01_accept"
    assert source == "ws03p01_accept"
    assert accepted == "ws03p02_serving"

    failed_db = accepted + "_retry_" + uuid4().hex
    retry_db = accepted + "_retry_" + uuid4().hex

    pg, ch = loader._connect()
    q = serving.identifier

    def inventory(database):
        return ch.query(
            "SELECT name, engine, create_table_query "
            "FROM system.tables "
            "WHERE database={db:String} ORDER BY name",
            parameters={"db": database},
        ).result_rows

    def snapshot():
        counts = []

        for name in serving.load_contract():
            physical = name + "__release_" + release

            count = ch.query(
                f"SELECT count() FROM "
                f"{q(accepted)}.{q(physical)}"
            ).result_rows[0][0]

            counts.append((name, count))

        return (
            ch.query(
                f"SELECT * FROM {q(source)}.`__active_release`"
            ).result_rows,
            inventory(source),
            inventory(accepted),
            counts,
        )

    try:
        with pg.cursor() as cur:
            cur.execute(
                "SELECT current_database(), "
                "current_setting('transaction_read_only')"
            )

            assert cur.fetchone() == (
                "mp_ws03_p01_accept", "on"
            )

        before = snapshot()

        assert len(before[0]) == 1
        assert before[0][0][0] == release
        assert len(before[2]) == 15

        print("PROTECTED_BASELINE=PASSED")

        for database in (failed_db, retry_db):
            assert ch.query(
                "SELECT count() FROM system.databases "
                "WHERE name={db:String}",
                parameters={"db": database},
            ).result_rows[0][0] == 0

        fault = FaultClient(ch)

        try:
            provisioning.provision(
                pg, fault, source, failed_db, release
            )

        except ControlledProvisionFailure:
            print("CONTROLLED_PARTIAL_FAILURE=CONFIRMED")

        else:
            raise AssertionError("Expected failure missing")

        partial = inventory(failed_db)

        assert fault.created_views == 3
        assert len(partial) == 3
        assert all(row[1] == "View" for row in partial)
        assert snapshot() == before

        print(f"PARTIAL_DATABASE={failed_db}")
        print("PARTIAL_VIEWS_PRESERVED=3/3")
        print("ACCEPTED_ARTIFACTS_UNCHANGED=PASSED")

        try:
            provisioning.provision(
                pg, ch, source, failed_db, release
            )

        except ValueError as exc:
            assert str(exc) == "Serving destination already exists"
            print("PARTIAL_OVERWRITE_REJECTED=PASSED")

        else:
            raise AssertionError("Partial overwrite allowed")

        assert inventory(failed_db) == partial

        provisioning.provision(
            pg, ch, source, retry_db, release
        )

        recovered = inventory(retry_db)

        assert len(recovered) == 15
        assert all(row[1] == "View" for row in recovered)
        assert inventory(failed_db) == partial

        for view in serving.load_contract():
            physical = view + "__release_" + release

            original = ch.query(
                f"SELECT count() FROM "
                f"{q(accepted)}.{q(physical)}"
            ).result_rows

            retry = ch.query(
                f"SELECT count() FROM "
                f"{q(retry_db)}.{q(physical)}"
            ).result_rows

            assert original == retry

        assert snapshot() == before

        with loader._publication_lock(pg):
            loader._verify_postgres_session(pg)

        print(f"RECOVERED_DATABASE={retry_db}")
        print("RECOVERED_VIEWS=15/15")
        print("RECOVERED_ROW_COUNT_PARITY=PASSED")
        print("PARTIAL_EVIDENCE_PRESERVED=PASSED")
        print("LOCK_REACQUISITION=PASSED")
        print("ACTIVE_RELEASE_UNCHANGED=PASSED")
        print("ACCEPTED_SERVING_UNCHANGED=PASSED")
        print("LIVE_RECOVERY_ACCEPTANCE=PASSED")
        print("SOURCE_DATA_WRITES=False")
        print("DATABASES_DELETED=False")

    finally:
        try:
            ch.close()
        finally:
            pg.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR_TYPE={type(exc).__name__}")
        raise SystemExit(1)