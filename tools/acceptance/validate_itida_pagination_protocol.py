"""User-executed, database-free two-session ITIDA pagination validation."""
import json
from bs4 import BeautifulSoup
from scrapers.sources.itida import ITIDAScraper


def page_identity(scraper, soup, expected):
    current = soup.select('.AspNetPagerCurrentPageButton')
    if len(current) != 1 or current[0].get_text(strip=True) != str(expected):
        raise ValueError('page_identity_unverified')
    scraper.extract_form(soup)
    identities = tuple(sorted(scraper.extract_event_links(soup)))
    if not identities or len(identities) != len(set(identities)):
        raise ValueError('event_identity_unverified')
    return identities


def validate():
    sessions = []
    for _ in range(2):
        scraper = ITIDAScraper(max_jobs=0, max_pages=2)
        try:
            scraper.load_robots()
            first = BeautifulSoup(scraper.fetch_html(scraper.EVENTS_URL), 'lxml')
            one = page_identity(scraper, first, 1)
            if scraper.extract_postback(first, 2) is None:
                raise ValueError('page_two_postback_missing')
            second = scraper.fetch_next_event_page(first, 2)
            two = page_identity(scraper, second, 2)
            if set(one).intersection(two):
                raise ValueError('pagination_overlap')
            sessions.append((one, two))
        finally:
            scraper.client.close()
    if sessions[0] != sessions[1]:
        raise ValueError('session_identity_mismatch')
    return {'protocol': 'passed', 'sessions': 2, 'pages_per_session': 2,
            'database_writes': 0, 'uncertain_post_retry': False}


if __name__ == '__main__':
    import logging
    logging.disable(logging.CRITICAL)
    try:
        result = validate()
    except Exception as error:
        allowed = {'ValueError', 'ConnectionError', 'Timeout', 'HTTPError', 'PermissionError'}
        result = {'protocol': 'failed', 'exception_type': type(error).__name__ if type(error).__name__ in allowed else 'other', 'database_writes': 0}
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(0 if result['protocol'] == 'passed' else 2)
