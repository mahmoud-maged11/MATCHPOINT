import re
import requests
from urllib3.exceptions import MaxRetryError, NewConnectionError

from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup

from scrapers.collection_limits import (
    validate_limit, limit_reached, below_limit,
    remaining_limit, limited_page_size, page_numbers,
)
from scrapers.base_scraper import BaseScraper
from scrapers.sources.itida_mapper import ITIDAMapper


class ITIDAScraper(BaseScraper):

    BASE_URL = "https://itida.gov.eg"

    PROGRAMS_URL = (
        BASE_URL + "/English/Programs/Pages/default.aspx"
    )

    EVENTS_URL = (
        BASE_URL
        + "/English/MediaCenter/Events/Pages/default.aspx"
    )

    USER_AGENT = "MATCHPOINT/1.0"

    def __init__(
        self,
        max_jobs=20,
        max_pages=10
    ):

        validate_limit(max_jobs, "max_jobs")

        validate_limit(max_pages, "max_pages")

        super().__init__("itida")

        self.max_jobs = max_jobs
        self.max_pages = max_pages

        self.robots = None
        self.stats = {}

    def load_robots(self):

        response = self.client.get(
            self.BASE_URL + "/robots.txt"
        )

        self.robots = RobotFileParser()

        self.robots.parse(
            response.text.splitlines()
        )

    def check_access(self, url):

        ITIDAMapper.normalize_url(url)

        if self.robots is None:
            raise RuntimeError("Robots not loaded")

        if not self.robots.can_fetch(
            self.USER_AGENT, url
        ):
            raise PermissionError(
                f"Robots denied: {url}"
            )

    def fetch_html(self, url):

        self.check_access(url)

        response = self.client.get(url)

        self.check_access(response.url)

        return response.text

    @classmethod
    def extract_program_links(cls, html):

        soup = ITIDAMapper.clean_soup(html)

        links = {}

        for anchor in soup.select("a[href]"):

            url = urljoin(
                cls.PROGRAMS_URL,
                anchor["href"]
            )

            try:
                url = ITIDAMapper.normalize_url(url)

                page_type, slug = (
                    ITIDAMapper.extract_identity(url)
                )

            except ValueError:
                continue

            if page_type != "program":
                continue

            if slug not in ITIDAMapper.PROGRAM_TYPES:
                continue

            links.setdefault(slug, url)

        return list(links.values())

    @classmethod
    def count_unsupported_program_links(cls, html):
        soup = ITIDAMapper.clean_soup(html)
        slugs = set()
        for anchor in soup.select("a[href]"):
            try:
                url = ITIDAMapper.normalize_url(urljoin(cls.PROGRAMS_URL, anchor["href"]))
                page_type, slug = ITIDAMapper.extract_identity(url)
            except ValueError:
                continue
            if (page_type == "program" and slug not in ITIDAMapper.PROGRAM_TYPES
                    and slug not in ITIDAMapper.OUT_OF_SCOPE_PROGRAM_SLUGS):
                slugs.add(slug)
        return len(slugs)

    @classmethod
    def extract_event_links(cls, soup):

        links = {}

        for anchor in soup.select(
            "main h4.listingHeader a[href]"
        ):

            url = urljoin(
                cls.EVENTS_URL,
                anchor["href"]
            )

            try:
                url = ITIDAMapper.normalize_url(url)

                page_type, slug = (
                    ITIDAMapper.extract_identity(url)
                )

            except ValueError:
                continue

            if page_type == "event":
                links.setdefault(slug, url)

        return list(links.values())

    @staticmethod
    def extract_postback(soup, page):

        selectors = (
            "a.AspNetPagerPagingButtonsClass[href], "
            "a.AspNetPagerPrevNextButtonsClass[href]"
        )

        for anchor in soup.select(selectors):

            if anchor.has_attr("disabled"):
                continue

            match = re.search(
                r"__doPostBack\('([^']+)','([^']+)'\)",
                anchor["href"]
            )

            if not match:
                continue

            target, argument = match.groups()

            if not target.endswith(
                "$_aspNetContentPager"
            ):
                continue

            if argument == str(page):
                return target, argument

        return None

    @classmethod
    def extract_form(cls, soup):

        form = soup.select_one("form#aspnetForm")

        if form is None:
            raise ValueError("ASP.NET form not found")

        action = urljoin(
            cls.EVENTS_URL,
            form.get("action") or cls.EVENTS_URL
        )

        if action != cls.EVENTS_URL:
            raise ValueError("Unexpected form action")

        if form.get("method", "").lower() != "post":
            raise ValueError("Unexpected form method")

        payload = {}

        for node in form.select("input[name]"):

            if node.has_attr("disabled"):
                continue

            kind = node.get("type", "text").lower()

            if kind in {
                "submit", "button", "image",
                "reset", "file", "password"
            }:
                continue

            if kind in {"checkbox", "radio"}:
                if not node.has_attr("checked"):
                    continue

            payload[node["name"]] = node.get(
                "value", ""
            )

        for node in form.select("select[name]"):

            if node.has_attr("disabled"):
                continue

            option = (
                node.select_one("option[selected]")
                or node.select_one("option")
            )

            if option:
                payload[node["name"]] = option.get(
                    "value",
                    option.get_text(strip=True)
                )

        if "__VIEWSTATE" not in payload:
            raise ValueError("VIEWSTATE not found")

        if "__EVENTVALIDATION" not in payload:
            raise ValueError("EVENTVALIDATION not found")

        return payload

    @staticmethod
    def verified_pre_delivery_failure(error):
        # Accept only the exact requests -> urllib3 establishment failure shape.
        # A proxy, TLS, read timeout, reset, or unclassified chain is ambiguous.
        if type(error) is not requests.ConnectionError or len(error.args) != 1:
            return False
        wrapped = error.args[0]
        return (type(wrapped) is MaxRetryError
                and isinstance(wrapped.reason, NewConnectionError))

    def _post_event_page(self, payload):
        # At most two total attempts. Retain cookies/VIEWSTATE because a verified
        # establishment failure sent no HTTP request and cannot change server state.
        for attempt in range(2):
            try:
                return self.client.post(self.EVENTS_URL, data=payload,
                                        headers={"Referer": self.EVENTS_URL})
            except requests.ConnectionError as error:
                if attempt or not self.verified_pre_delivery_failure(error):
                    raise
        raise RuntimeError("Unreachable pagination recovery state")

    def fetch_next_event_page(self, soup, page):

        postback = self.extract_postback(
            soup, page
        )

        if postback is None:
            return None

        target, argument = postback

        payload = self.extract_form(soup)

        payload["__EVENTTARGET"] = target
        payload["__EVENTARGUMENT"] = argument

        self.check_access(self.EVENTS_URL)

        self._diagnostic_stage = "event_page_post"
        response = self._post_event_page(payload)

        self.check_access(response.url)

        return BeautifulSoup(
            response.text, "lxml"
        )

    def collect_detail(self, url, seen_ids):

        page_type, slug = (
            ITIDAMapper.extract_identity(url)
        )

        identity = f"{page_type}:{slug}"
        self._diagnostic_stage = "program_detail" if page_type == "program" else "event_detail"

        if identity in seen_ids:
            self.stats["duplicates"] += 1
            return None

        seen_ids.add(identity)

        try:
            html = self.fetch_html(url)

        except requests.HTTPError as error:

            response = error.response

            if (
                response is not None
                and response.status_code in {404, 410}
            ):
                self.stats["unavailable"] += 1
                return None

            raise

        self.stats["details_fetched"] += 1

        try:
            opportunity = ITIDAMapper.map_page(
                html, url
            )

        except (ValueError, TypeError) as error:

            if str(error) in {"Unsupported program type", "Unsupported event category"}:
                self.stats["unsupported"] += 1
            else:
                self.stats["invalid"] += 1

            self.record_invalid(
                raw_payload={
                    "source_url": url,
                    "page_type": page_type,
                    "slug": slug
                },
                error_type=type(error).__name__,
                error_message=str(error),
                source_url=url
            )

            return None

        self.stats["accepted"] += 1
        self.stats[page_type + "s"] += 1
        self.stats[opportunity.status] += 1

        return opportunity

    def collect_programs(self, limit, seen_ids):

        results = []
        self.program_stop_reason = "requested_limit"

        if limit == 0:
            return results

        html = self.fetch_html(
            self.PROGRAMS_URL
        )

        links = self.extract_program_links(html)
        self.stats["unsupported"] += self.count_unsupported_program_links(html)

        self.stats["programs_discovered"] = len(links)

        for url in links:

            if limit_reached(len(results), limit):
                break

            opportunity = self.collect_detail(
                url, seen_ids
            )

            if opportunity is not None:
                results.append(opportunity)
                self._collected_results.append(opportunity)

        self.program_stop_reason = ("requested_limit" if limit_reached(len(results), limit)
                                    and len(seen_ids) < len(links) else "source_exhausted")
        return results

    def collect_events(self, limit, seen_ids):

        results = []
        self.event_stop_reason = "requested_limit"

        if limit == 0:
            return results

        self._diagnostic_stage = "event_listing_get"
        html = self.fetch_html(
            self.EVENTS_URL
        )

        soup = BeautifulSoup(html, "lxml")

        discovered = set()

        for page in page_numbers(self.max_pages):

            self.stats["event_pages"] += 1

            links = self.extract_event_links(soup)

            if not links:

                if page == 1:
                    raise ValueError(
                        "No event links found"
                    )

                self.event_stop_reason = "source_exhausted"
                break

            new_links = []

            for url in links:

                _, slug = (
                    ITIDAMapper.extract_identity(url)
                )

                if slug in discovered:
                    self.stats["duplicates"] += 1
                    continue

                discovered.add(slug)
                new_links.append(url)

            self.stats["events_discovered"] = len(
                discovered
            )

            if not new_links:
                self.event_stop_reason = "repeated_page"
                break

            # Preserve the listing session and its state
            # before requesting individual detail pages.
            remaining = remaining_limit(limit, len(results))

            next_soup = None

            if (
                below_limit(page, self.max_pages)
                and (remaining is None or len(new_links) < remaining)
            ):
                next_soup = self.fetch_next_event_page(
                    soup, page + 1
                )

            for url in new_links:

                if limit_reached(len(results), limit):
                    break

                opportunity = self.collect_detail(
                    url, seen_ids
                )

                if opportunity is not None:
                    results.append(opportunity)
                    self._collected_results.append(opportunity)

            if limit_reached(len(results), limit):
                if (remaining is None or len(new_links) <= remaining) and self.extract_postback(soup, page + 1) is None:
                    self.event_stop_reason = "source_exhausted"
                break

            if limit_reached(page, self.max_pages):
                if self.extract_postback(soup, page + 1) is None:
                    self.event_stop_reason = "source_exhausted"
                break

            if next_soup is None:

                next_soup = self.fetch_next_event_page(
                    soup, page + 1
                )

            if next_soup is None:
                self.event_stop_reason = "source_exhausted"
                break

            soup = next_soup

        return results

    def scrape(self):

        self.stats = {
            "programs_discovered": 0,
            "events_discovered": 0,
            "event_pages": 0,
            "details_fetched": 0,
            "duplicates": 0,
            "unavailable": 0,
            "invalid": 0,
            "unsupported": 0,
            "accepted": 0,
            "programs": 0,
            "events": 0,
            "active": 0,
            "closed": 0,
            "expired": 0,
            "unknown": 0
        }

        self._diagnostic_stage = "robots"
        self._collected_results = []
        try:
            self.load_robots()

            seen_ids = set()

            self._diagnostic_stage = "programs"
            program_limit = None if self.max_jobs is None else self.max_jobs // 2
            programs = self.collect_programs(
                program_limit,
                seen_ids
            )

            self._diagnostic_stage = "events"
            event_limit = remaining_limit(self.max_jobs, len(programs))
            events = self.collect_events(
                event_limit,
                seen_ids
            )
        except Exception as error:
            kind = type(error).__name__
            if kind not in {"HTTPError", "ConnectionError", "Timeout", "PermissionError", "ValueError", "TypeError", "KeyError", "RuntimeError"}:
                kind = "other"
            stage = self._diagnostic_stage
            if stage not in {"robots", "programs", "program_detail", "events", "event_detail", "event_listing_get", "event_page_post"}:
                stage = "other"
            category = "connection_error" if isinstance(error, requests.ConnectionError) else "timeout" if isinstance(error, requests.Timeout) else "not_connection"
            self.logger.error(
                "MATCHPOINT_SOURCE_DIAGNOSTIC rule_id=itida_collection_failure"
                " | stage=%s | exception_type=%s | connection_category=%s",
                stage, kind, category,
            )
            # Keep records completed before a later traversal failure. The CLI
            # persists these as partial evidence; source_error keeps the run
            # blocking for operational handoff.
            self.stop_reason = "source_error"
            self.logger.info("ITIDA partial collection stats: %s", self.stats)
            if self._collected_results:
                return list(self._collected_results)
            raise

        results = programs + events

        reasons = {self.program_stop_reason, self.event_stop_reason}
        self.stop_reason = ("repeated_page" if "repeated_page" in reasons else
                            "requested_limit" if "requested_limit" in reasons else
                            "unsupported_record" if self.stats["unsupported"] else
                            "source_exhausted")

        self.logger.info(
            f"ITIDA collection stats: {self.stats}"
        )

        return results
