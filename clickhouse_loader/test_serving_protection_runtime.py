"""Live protection checks against isolated serving artifacts."""

import os
import logging

import gold_loader as loader
import provision_serving_views as provisioning
import serving_views as serving

logging.disable(logging.CRITICAL)


def main():
    source = os.environ["CH_DATABASE"]
    destination = os.environ["SERVING_DATABASE"]
    release = os.environ["ACCEPTANCE_RELEASE"]

    assert os.environ["MATCHPOINT_ENVIRONMENT"] == "acceptance"
    assert os.environ["PG_DATABASE"] == "mp_ws03_p01_accept"
    assert source == "ws03p01_accept"
    assert destination == "ws03p02_serving"

    pg, ch = loader._connect()
    contender_pg = None
    contender_ch = None

    q = serving.identifier

    pointer_sql = (
        f"SELECT * FROM {q(source)}.`__active_release`"
    )

    def snapshot():
        objects = ch.query(
            "SELECT database, name, engine, create_table_query "
            "FROM system.tables "
            "WHERE database IN ({source:String}, {dest:String}) "
            "ORDER BY database, name",
            parameters={
                "source": source,
                "dest": destination,
            },
        ).result_rows

        counts = []

        for view in serving.load_contract():
            name = view + "__release_" + release

            count = ch.query(
                f"SELECT count() FROM "
                f"{q(destination)}.{q(name)}"
            ).result_rows[0][0]

            counts.append((name, count))

        return (
            ch.query(pointer_sql).result_rows,
            objects,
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

        contender_pg, contender_ch = loader._connect()

        with loader._publication_lock(pg):
            loader._verify_postgres_session(pg)

            try:
                with loader._publication_lock(contender_pg):
                    raise AssertionError(
                        "Concurrent lock unexpectedly acquired"
                    )

            except AssertionError:
                raise

            except Exception as exc:
                lock_error_type = type(exc)

                print(
                    "LOCK_CONTENTION_ERROR_TYPE="
                    + lock_error_type.__name__
                )

            try:
                provisioning.provision(
                    contender_pg,
                    contender_ch,
                    source,
                    destination,
                    release,
                )

            except lock_error_type:
                print("CONCURRENT_PROVISION_REJECTED=PASSED")

            else:
                raise AssertionError(
                    "Concurrent provisioning was not rejected"
                )

            loader._verify_postgres_session(pg)

            assert snapshot() == before

            print("CONCURRENT_ATTEMPT_NO_MUTATION=PASSED")

        try:
            provisioning.provision(
                pg, ch, source, destination, release
            )

        except ValueError as exc:
            if str(exc) != "Serving destination already exists":
                raise

            print("EXISTING_DESTINATION_REJECTED=PASSED")

        else:
            raise AssertionError(
                "Existing destination was not rejected"
            )

        assert snapshot() == before

        print("EXISTING_DESTINATION_NO_MUTATION=PASSED")

        with loader._publication_lock(contender_pg):
            loader._verify_postgres_session(contender_pg)

            print("LOCK_REACQUISITION=PASSED")

        assert snapshot() == before

        print("PROTECTED_SERVING_VIEWS=15/15")
        print("PROTECTED_SOURCE_INVENTORY=PASSED")
        print("ACTIVE_RELEASE_UNCHANGED=PASSED")
        print("LIVE_PROTECTION_ACCEPTANCE=PASSED")
        print("DATABASE_WRITES=False")

    finally:
        if contender_ch is not None:
            contender_ch.close()

        if contender_pg is not None:
            contender_pg.close()

        ch.close()
        pg.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR_TYPE={type(exc).__name__}")
        raise SystemExit(1)