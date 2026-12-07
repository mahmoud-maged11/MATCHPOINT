"""Bounded, sanitized source check for WS01-P01; writes no opportunity data."""
import contextlib
import io
import json
import sys

from scrapers.sources.wuzzuf_api import WuzzufAPIScraper
from scrapers.sources.forasna import ForasnaScraper
from scrapers.sources.egyincs import EgyincsScraper
from scrapers.sources.itida import ITIDAScraper
from scrapers.sources.nti import NTIScraper
from scrapers.sources.devpost import DevpostScraper
from scrapers.sources.itida_mapper import ITIDAMapper
from bs4 import BeautifulSoup
from urllib.parse import urljoin


FACTORIES = {
    "wuzzuf_jobs": lambda: WuzzufAPIScraper(max_jobs=2, page_size=2, max_pages=2),
    "forasna_jobs": lambda: ForasnaScraper(max_jobs=2, max_pages=2),
    "egyincs_jobs": lambda: EgyincsScraper(max_jobs=2, page_size=2, max_pages=2, endpoint="jobs"),
    "egyincs_courses": lambda: EgyincsScraper(max_jobs=2, page_size=2, max_pages=2, endpoint="lp_course"),
    "itida_programs_events": lambda: ITIDAScraper(max_jobs=2, max_pages=2),
    "nti_training": lambda: NTIScraper(max_jobs=2, max_pages=3),
    "devpost_hackathons": lambda: DevpostScraper(max_jobs=2, max_pages=2),
    "wuzzuf_traversal": lambda: WuzzufAPIScraper(max_jobs=21, page_size=20, max_pages=2),
    "egyincs_jobs_traversal": lambda: EgyincsScraper(max_jobs=21, page_size=20, max_pages=2, endpoint="jobs"),
    "egyincs_courses_traversal": lambda: EgyincsScraper(max_jobs=21, page_size=20, max_pages=2, endpoint="lp_course"),
    "forasna_traversal": lambda: ForasnaScraper(max_jobs=21, max_pages=2),
    "itida_traversal": lambda: ITIDAScraper(max_jobs=20, max_pages=2),
    "nti_traversal": lambda: NTIScraper(max_jobs=20, max_pages=3),
    "devpost_traversal": lambda: DevpostScraper(max_jobs=21, max_pages=2),
}


def main(unit):
    if unit == "itida_catalog":
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                scraper = ITIDAScraper(max_jobs=1, max_pages=1)
                scraper.load_robots()
                html = scraper.fetch_html(scraper.PROGRAMS_URL)
                scraper.client.close()
            entries = {}
            for anchor in BeautifulSoup(html, "lxml").select("a[href]"):
                try:
                    kind, slug = ITIDAMapper.extract_identity(
                        ITIDAMapper.normalize_url(urljoin(scraper.PROGRAMS_URL, anchor["href"])))
                except ValueError:
                    continue
                if kind == "program" and slug not in ITIDAMapper.PROGRAM_TYPES:
                    entries[slug] = anchor.get_text(" ", strip=True)[:80]
            print(json.dumps({"unit": unit, "entries": entries}, ensure_ascii=False))
            return 0
        except Exception as exc:
            print(json.dumps({"unit": unit, "status": "failed", "error_type": type(exc).__name__}))
            return 1
    if unit == "itida_details":
        slugs = ("itac-cfp", "acceleratorprogram", "esitip", "export-it", "graduation",
                 "egyptmakeselectronics", "ngo", "ici", "secc-offerings",
                 "secc-digital-transformation-for-it-companies", "business-environment",
                 "location-advantage", "industry-outlook", "talent-landscape",
                 "innovation-ecosystem", "government-support",
                 "digital-egypt-strategy-for-offshoring-industry-2022-2026")
        output = {}
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                scraper = ITIDAScraper(max_jobs=1, max_pages=1)
                scraper.load_robots()
                for slug in slugs:
                    url = scraper.BASE_URL + "/English/Programs/" + slug + "/Pages/default.aspx"
                    try:
                        soup = ITIDAMapper.clean_soup(scraper.fetch_html(url))
                        title = ITIDAMapper.node_text(soup.select_one("h1.briefHeader, h1.mainTitle"))
                        sections = ITIDAMapper.extract_program_sections(soup)
                        output[slug] = {"title": title[:100], "sections": len(sections),
                                        "summary": " ".join(sections)[:200]}
                    except Exception as exc:
                        output[slug] = {"error_type": type(exc).__name__}
                scraper.client.close()
            print(json.dumps({"unit": unit, "details": output}, ensure_ascii=False))
            return 0
        except Exception as exc:
            print(json.dumps({"unit": unit, "status": "failed", "error_type": type(exc).__name__}))
            return 1
    if unit == "itida_new_types":
        slugs = ("acceleratorprogram", "secc-digital-transformation-for-it-companies",
                 "itac-cfp", "esitip", "export-it", "graduation", "ngo", "ici")
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                scraper = ITIDAScraper(max_jobs=2, max_pages=1)
                scraper.load_robots()
                records = []
                for slug in slugs:
                    url = scraper.BASE_URL + "/English/Programs/" + slug + "/Pages/default.aspx"
                    records.append(ITIDAMapper.map_page(scraper.fetch_html(url), url))
                scraper.client.close()
            print(json.dumps({"unit": unit, "count": len(records),
                              "types": [record.opportunity_type for record in records],
                              "missing_required": sum(not all((record.source_name, record.source_url,
                                   record.title, record.opportunity_type)) for record in records)}))
            return 0
        except Exception as exc:
            print(json.dumps({"unit": unit, "status": "failed", "error_type": type(exc).__name__}))
            return 1
    if unit not in FACTORIES:
        raise SystemExit(2)
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            scraper = FACTORIES[unit]()
            records = scraper.run()
        missing = sum(not all((item.source_name, item.source_url, item.title,
                               item.opportunity_type)) for item in records)
        result = {"unit": unit, "status": "ok", "count": len(records),
                  "stop_reason": getattr(scraper, "stop_reason", "unknown"),
                  "missing_required": missing,
                  "listing_pages": scraper.stats.get("pages", scraper.stats.get("listing_pages",
                                   scraper.stats.get("event_pages", 0))),
                  "invalid": scraper.stats.get("invalid", 0),
                  "unsupported": scraper.stats.get("unsupported", 0)}
    except Exception as exc:
        result = {"unit": unit, "status": "failed", "error_type": type(exc).__name__}
    if result["status"] == "ok":
        failures = []

        if result["count"] <= 0:
            failures.append("empty_collection")

        if result["missing_required"] != 0:
            failures.append("missing_required_fields")

        if result["stop_reason"] not in (
            "requested_limit", "source_exhausted"
        ):
            failures.append("invalid_stop_reason")

        if result["unsupported"] != 0:
            failures.append("unsupported_content")

        if unit == "nti_traversal":
            if result["stop_reason"] != "requested_limit":
                failures.append("nti_stop_reason_mismatch")
            if result["count"] != 20:
                failures.append("nti_count_mismatch")
            if result["listing_pages"] != 3:
                failures.append("nti_traversal_incomplete")
            if result["invalid"] != 0:
                failures.append("nti_invalid_records")

        result["acceptance_failures"] = failures
        if failures:
            result["status"] = "failed"

    print(json.dumps(result))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
