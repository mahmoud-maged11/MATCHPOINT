from contextlib import nullcontext
from unittest.mock import Mock
from uuid import uuid4
import pytest
import requests
from scrapers.sources.egyincs import EgyincsScraper
from scrapers.sources.egyincs_mapper import EgyincsMapper
from scrapers.storage import bronze
from scrapers.utils.hashing import generate_content_hash
from tests.test_egyincs import make_record


@pytest.mark.parametrize('status', [401,403])
def test_full_jobs_denial_keeps_valid_opportunities_without_retry(status):
    s=EgyincsScraper(endpoint='jobs',max_jobs=None,max_pages=None,optional_company_enrichment=True)
    s.load_robots=Mock();s.invalid_records=[]
    records=[make_record(101),make_record(102)]
    response=requests.Response();response.status_code=status
    s.fetch_page=Mock(return_value=(records,1))
    s.fetch=Mock(side_effect=requests.HTTPError(response=response))
    try:
        for _ in range(2):
            s.fetch.reset_mock();items=s.scrape()
            assert len(items)==2 and all(i.organization is None for i in items)
            assert all(i.raw_payload['company_enrichment_status']=='authorization_unavailable' for i in items)
            assert s.fetch.call_count==1
            assert s.stats['company_access_failures']==1
            assert s.stats['company_enrichment_optional']==2
            assert s.stop_reason=='source_exhausted'
            assert s.rejection_policy_satisfied()
    finally:s.client.close()


@pytest.mark.parametrize('status', [401,403])
def test_listing_authorization_stays_blocking(status):
    s=EgyincsScraper(endpoint='jobs',max_jobs=None,max_pages=None,optional_company_enrichment=True)
    s.load_robots=Mock();s.invalid_records=[]
    response=requests.Response();response.status_code=status
    s.fetch_page=Mock(side_effect=requests.HTTPError(response=response))
    try:
        with pytest.raises(requests.HTTPError):s.scrape()
    finally:s.client.close()


def test_optional_enrichment_not_authorized_for_courses_or_incremental():
    from tests.test_egyincs_incremental import make_window
    for kwargs in [dict(endpoint='lp_course'),dict(endpoint='jobs',incremental_window=make_window())]:
        with pytest.raises(ValueError):EgyincsScraper(optional_company_enrichment=True,**kwargs)


@pytest.mark.parametrize('previous,expected', [
    (('Known Company','100','101'),'Known Company'),
    (('Known Company','999','101'),None),
    (('Known Company','100','999'),None),
    ((None,'100','101'),None),
    (None,None),
])
def test_persistence_retains_only_same_listing_and_company_and_truthful_raw(monkeypatch,previous,expected):
    item=EgyincsMapper.map_record(make_record(101),endpoint='jobs')
    item=item.model_copy(update={'raw_payload':{**item.raw_payload,'company_enrichment_status':'authorization_unavailable'}})
    original=item.model_dump(mode='json')
    old_hash=generate_content_hash(item.model_copy(update={'organization':expected}))
    class Cursor:
        outcome='unchanged'
        calls=[]
        def __enter__(self):return self
        def __exit__(self,*_):return False
        def execute(self,sql,params=None):
            self.sql=sql;self.params=params;self.calls.append((sql,params))
            if sql.startswith('INSERT INTO bronze.ingestion_observations'):self.outcome=params[-1]
        def fetchone(self):
            if self.sql.startswith('SELECT status,'):return ('running','egyincs','jobs','api',{'load_strategy':'full'})
            if self.sql.startswith('SELECT organization,'):return previous
            if self.sql.startswith('INSERT INTO bronze.source_listings'):return ('listing-101',1,False)
            if self.sql.startswith('SELECT observation_hash'):return None
            if self.sql.startswith('SELECT content_hash'):return (old_hash,1)
            if 'COUNT(*) FILTER' in self.sql:return (0,0,1)
            if 'COUNT(*) FROM bronze.invalid_records' in self.sql:return (0,)
            raise AssertionError('Unexpected persistence read')
    cursor=Cursor()
    class Connection:
        def __enter__(self):return self
        def __exit__(self,*_):return False
        def cursor(self):return cursor
        def rollback(self):raise AssertionError('Unexpected rollback')
    monkeypatch.setattr(bronze,'_write_connection',lambda _:nullcontext(Connection()))
    for _ in range(2):
        result=bronze.persist_collection([item],source='egyincs',scope='jobs',mode='api',strategy='full',status='completed',run_id=str(uuid4()))
        assert result['status']=='completed' and result['counters']=={'received':1,'accepted':1,'rejected':0}
        inserts=[params for sql,params in cursor.calls if sql.startswith('INSERT INTO bronze.source_listings')]
        assert inserts[-1][5]==expected
        assert inserts[-1][-1].adapted==original
    assert item.organization is None and item.model_dump(mode='json')==original
    assert not any(sql.startswith('INSERT INTO bronze.source_listing_history') for sql,_ in cursor.calls)
