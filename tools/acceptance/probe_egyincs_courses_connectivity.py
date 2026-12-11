"""User-run only: bounded Courses connectivity, no database access."""
import contextlib,io,json
from scrapers.sources.egyincs import EgyincsScraper


def diagnostic():
    stage='construction';scraper=None
    try:
        scraper=EgyincsScraper(endpoint='lp_course',max_jobs=1,max_pages=1)
        stage='robots';scraper.load_robots()
        stage='course_listing_get';records,total=scraper.fetch_page('lp_course',1,1)
        if not records or len(records)>1:
            return {'connectivity':'failed','stage':stage,'reason':'unexpected_record_count','database_writes':0}
        return {'connectivity':'passed','record_count':len(records),'database_writes':0,'full_collection':False}
    except Exception as error:
        allowed={'ConnectionError','Timeout','HTTPError','PermissionError','ValueError'}
        return {'connectivity':'failed','stage':stage,'exception_type':type(error).__name__ if type(error).__name__ in allowed else 'other','database_writes':0}
    finally:
        if scraper is not None:scraper.client.close()


if __name__=='__main__':
    try:
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):result=diagnostic()
    except Exception:
        result={'connectivity':'failed','stage':'cleanup','exception_type':'other','database_writes':0}
    print(json.dumps(result,sort_keys=True))
    raise SystemExit(0 if result['connectivity']=='passed' else 2)
