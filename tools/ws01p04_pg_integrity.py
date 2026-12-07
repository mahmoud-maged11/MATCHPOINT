from contextlib import closing
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from scrapers.models import Opportunity
from scrapers.storage import bronze


def query(sql, params=()):
    with closing(bronze.connect()) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def main():
    assert query("SELECT current_database(), current_user") == [
        ("mp_p04_accept", "mp_accept")
    ]

    identity = "p04-fixture-" + uuid4().hex
    start = datetime.now(timezone.utc) - timedelta(minutes=10)

    def item(offset, title="Fixture A", skills=None, key=identity):
        return Opportunity(
            source_name="wuzzuf",
            source_opportunity_id=key,
            source_url="https://wuzzuf.net/jobs/p/acceptance-fixture",
            title=title,
            organization="Acceptance fixture",
            opportunity_type="job",
            required_skills=skills,
            collected_at=start + timedelta(seconds=offset),
            raw_payload={"fixture": True},
        )

    def persist(items, status="completed", run_id=None):
        return bronze.persist_collection(
            items,
            source="wuzzuf",
            scope="default",
            mode="api",
            strategy="bounded",
            status=status,
            run_id=run_id or str(uuid4()),
        )

    def state():
        return query(
            "SELECT title, content_version, required_skills, "
            "first_seen_at, last_seen_at, content_hash, "
            "last_collection_run_id "
            "FROM bronze.source_listings "
            "WHERE source_name=%s AND source_identity_key=%s",
            ("wuzzuf", "id:" + identity),
        )

    def history():
        return query(
            "SELECT count(*) FROM bronze.source_listing_history h "
            "JOIN bronze.source_listings s USING(source_listing_id) "
            "WHERE s.source_name=%s AND s.source_identity_key=%s",
            ("wuzzuf", "id:" + identity),
        )[0][0]

    def reject(items, status="completed"):
        before = state()
        versions = history()
        rid = str(uuid4())

        try:
            persist(items, status=status, run_id=rid)
        except ValueError:
            pass
        else:
            raise AssertionError("ExpectedRejection")

        assert state() == before
        assert history() == versions
        assert not query(
            "SELECT 1 FROM bronze.collection_runs WHERE run_id=%s",
            (rid,),
        )

    persist([item(0)])
    assert state()[0][1:3] == (1, None)
    assert history() == 1
    print("INITIAL_NULL_PERSISTENCE=PASSED")

    persist([item(1)])
    assert history() == 1
    assert state()[0][1] == 1
    print("UNCHANGED_REFRESH=PASSED")

    persist([item(2, skills=[])])
    assert state()[0][1:3] == (2, [])
    assert history() == 2
    print("NULL_EMPTY_DISTINCTION=PASSED")

    persist([item(3, title="Fixture B", skills=[])])
    assert state()[0][1] == 3
    assert history() == 3

    reject([item(2)])
    reject([item(2)], status="partial")
    reject([item(3, title="Conflicting fixture")])
    print("FRESHNESS_AND_ROLLBACK=PASSED")

    persist([item(3, title="Fixture B", skills=[])])
    assert history() == 3

    duplicate = item(4, title="Fixture B", skills=[])
    result = persist([duplicate, duplicate])
    assert result["accepted"] == 1
    assert history() == 3
    print("DUPLICATE_PROTECTION=PASSED")

    new_key = identity + "-rollback"
    reject([item(5, key=new_key), item(1)])

    assert not query(
        "SELECT 1 FROM bronze.source_listings "
        "WHERE source_name=%s AND source_identity_key=%s",
        ("wuzzuf", "id:" + new_key),
    )
    print("BATCH_ATOMICITY=PASSED")

    persist([item(6)])
    final = state()

    assert len(final) == 1
    assert final[0][1:3] == (4, None)
    assert final[0][3] == start
    assert final[0][4] == start + timedelta(seconds=6)
    assert history() == 4

    print("CONTENT_HISTORY_AND_IDENTITY=PASSED")
    print("P04_POSTGRES_INTEGRITY=PASSED")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("ERROR_TYPE=" + type(exc).__name__)
        raise SystemExit(1) from None
