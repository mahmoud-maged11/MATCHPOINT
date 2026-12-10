from datetime import datetime, timezone
from urllib.robotparser import RobotFileParser

import requests

from scrapers.collection_limits import (
    validate_limit, limit_reached, below_limit,
    remaining_limit, limited_page_size, page_numbers,
)
from scrapers.base_scraper import BaseScraper
from scrapers.sources.egyincs_mapper import EgyincsMapper
from scrapers.incremental_window import IncrementalWindow, PaginationEvidence


class EgyincsScraper(BaseScraper):

    BASE_URL = "https://egyincs.com"
    API_URL = BASE_URL + "/wp-json/wp/v2"
    USER_AGENT = "MATCHPOINT/1.0"

    JOB_FIELDS = ",".join([
        "id",
        "title",
        "link",
        "date_gmt",
        "status",
        "content",
        "jobs-type",
        "jobs-career",
        "jobs-experience",
        "jobs-qualification",
        "jobs-categories",
        "jobs-skills",
        "jobs-major",
        "jobs-industry",
        "felan_location",
        "felan_state",
        "jobs-workplace",
        "felan-jobs_select_company",
        "felan-jobs_salary_show",
        "felan-jobs_salary_rate",
        "felan-jobs_currency_type",
        "felan-jobs_salary_minimum",
        "felan-jobs_salary_maximum",
        "felan-jobs_closing_date",
        "felan-jobs_apply_external",
        "_links",
        "_embedded",
    ])
    COURSE_FIELDS = (
        "id,title,link,date_gmt,status,content,"
        "course_category,_links,_embedded"
    )

    def __init__(
        self,
        max_jobs=20,
        page_size=20,
        max_pages=10,
        endpoint="all",
        incremental_window=None,
        optional_company_enrichment=False,
    ):

        validate_limit(max_jobs, "max_jobs")
        validate_limit(max_pages, "max_pages")

        if not 1 <= page_size <= 20:
            raise ValueError("Page size must be 1-20")

        if endpoint not in {"all", "jobs", "lp_course"}:
            raise ValueError("Invalid endpoint")

        super().__init__("egyincs")

        self.max_jobs = max_jobs
        self.page_size = page_size
        self.max_pages = max_pages
        self.endpoint = endpoint

        if incremental_window is not None:
            if not isinstance(incremental_window, IncrementalWindow):
                raise TypeError("Invalid incremental window")
            if endpoint not in {"jobs", "lp_course"}:
                raise ValueError("Incremental collection requires one endpoint")

        if type(optional_company_enrichment) is not bool or (optional_company_enrichment and (endpoint != "jobs" or incremental_window is not None)):
            raise ValueError("Optional enrichment requires non-incremental Jobs collection")
        self.optional_company_enrichment = optional_company_enrichment
        self.incremental_window = incremental_window
        self.pagination_evidence = None

        self.company_cache = {}
        self.company_access_blocked = False
        self.stats = {}
        self.robots = None
        self.rejection_policy = {"max_count": 1, "max_rate": 0.001, "eligible_reasons": {"opportunity_type"}}

    def load_robots(self):

        response = self.client.get(
            self.BASE_URL + "/robots.txt"
        )

        self.robots = RobotFileParser()

        self.robots.parse(
            response.text.splitlines()
        )

    def fetch(self, endpoint, params=None):

        url = f"{self.API_URL}/{endpoint}"

        prepared = requests.Request(
            "GET",
            url,
            params=params
        ).prepare()

        if (
            self.robots is None
            or not self.robots.can_fetch(
                self.USER_AGENT,
                prepared.url
            )
        ):
            raise PermissionError(
                "Egyincs API URL disallowed by robots.txt"
            )

        try:
            return self.client.get(url, params=params)
        except requests.HTTPError as exc:
            response = exc.response
            status = response.status_code if response is not None else 0
            if type(status) is not int or not 100 <= status <= 599:
                status = 0
            operation = "company" if endpoint.startswith("company/") else "listing"
            page = (params or {}).get("page", 0)
            if type(page) is not int or page < 0:
                page = 0
            self.logger.error(
                "MATCHPOINT_SOURCE_DIAGNOSTIC rule_id=egyincs_http_failure"
                " | operation=%s | http_status=%d | page=%d",
                operation, status, page,
            )
            raise

    def fetch_page(self, endpoint, page, limit):

        incremental = self.incremental_window is not None

        if incremental:
            if endpoint != self.endpoint:
                raise ValueError("Incremental endpoint mismatch")

            if page == 1:
                self.pagination_evidence = PaginationEvidence(
                    self.incremental_window,
                    limit,
                )
            elif (
                self.pagination_evidence is None
                or self.pagination_evidence.page_size != limit
            ):
                raise ValueError("Invalid incremental pagination state")

        fields = (
            self.JOB_FIELDS
            if endpoint == "jobs"
            else self.COURSE_FIELDS
        )

        params = {
            "per_page": limit,
            "page": page,
            "orderby": "date",
            "order": "desc",
            "_embed": "wp:term",
            "_fields": fields + (",modified_gmt" if incremental else ""),
        }

        if incremental:
            params.update(self.incremental_window.api_params())
            params["orderby"] = "id"
            params["order"] = "asc"

        response = self.fetch(endpoint, params)
        records = response.json()

        if not isinstance(records, list):
            raise ValueError("Unexpected Egyincs API response")

        raw_pages = response.headers.get("X-WP-TotalPages")
        total_pages = int(raw_pages) if raw_pages is not None else None

        if total_pages is not None and total_pages < 0:
            raise ValueError("Invalid pagination metadata")

        if incremental:
            raw_total = response.headers.get("X-WP-Total")

            if raw_total is None or total_pages is None:
                raise ValueError("Missing incremental pagination metadata")

            self.pagination_evidence.observe(
                page=page,
                records=records,
                total=int(raw_total),
                total_pages=total_pages,
            )

        return records, total_pages

    def fetch_company_name(self, company_id):

        if company_id is None:
            return None

        company_id = str(company_id).strip()

        if (
            not company_id.isascii()
            or not company_id.isdigit()
            or int(company_id) <= 0
        ):
            return None

        if company_id in self.company_cache:
            return self.company_cache[company_id]

        if self.company_access_blocked:
            self.stats["company_enrichment_deferred"] += 1
            return None

        try:

            response = self.fetch(
                f"company/{company_id}",
                {"_fields": "id,title"},
            )

        except requests.HTTPError as exc:

            if (
                exc.response is not None
                and exc.response.status_code == 404
            ):
                self.company_cache[company_id] = None
                return None

            if (
                exc.response is not None
                and exc.response.status_code in (401, 403)
            ):
                self.company_access_blocked = True
                self.stats["company_access_failures"] += 1
                self.stats["company_enrichment_deferred"] += 1
                return None

            raise

        data = response.json()

        if not isinstance(data, dict):
            raise ValueError(
                "Unexpected company response"
            )

        if str(data.get("id")) != company_id:
            raise ValueError("Company ID mismatch")

        name = EgyincsMapper.rendered_text(
            data.get("title")
        )

        self.company_cache[company_id] = name

        return name

    def collect_endpoint(
        self,
        endpoint,
        limit,
        seen_ids,
    ):

        opportunities = []
        stop_reason = "requested_limit"

        # Keep page size fixed during pagination.
        page_size = limited_page_size(self.page_size, limit)

        for page in page_numbers(self.max_pages):

            try:
                records, total_pages = self.fetch_page(
                    endpoint,
                    page,
                    page_size,
                )
            except requests.HTTPError:
                if not opportunities:
                    raise
                stop_reason = "source_error"
                break

            self.stats["pages"] += 1
            self.stats["fetched"] += len(records)

            if not records:
                stop_reason = "source_exhausted"
                break

            new_ids = 0

            observed_at = datetime.now(timezone.utc)

            page_fully_processed = True

            for record in records:

                if limit_reached(len(opportunities), limit):
                    page_fully_processed = False
                    break

                source_id = None

                try:

                    if not isinstance(record, dict):
                        raise ValueError("Invalid record")

                    source_id = record.get("id")

                    if (
                        type(source_id) is not int
                        or source_id <= 0
                    ):
                        raise ValueError("Invalid source ID")

                    if source_id in seen_ids:

                        self.stats["duplicates"] += 1
                        continue

                    seen_ids.add(source_id)
                    new_ids += 1

                    if record.get("status") != "publish":

                        self.stats["unpublished"] += 1
                        continue

                    opportunity = EgyincsMapper.map_record(
                        record,
                        endpoint=endpoint,
                        observed_at=observed_at,
                    )

                except (
                    ValueError,
                    TypeError,
                    KeyError,
                    AttributeError,
                ) as exc:

                    reason = {
                        "Missing or ambiguous opportunity type": "opportunity_type",
                        "Missing opportunity title": "title",
                        "Missing source URL": "source_url",
                        "Invalid Egyincs source URL": "source_url",
                        "Invalid source ID": "source_id",
                    }.get(str(exc), "other_validation")

                    self.logger.warning(
                        "MATCHPOINT_SOURCE_DIAGNOSTIC rule_id=egyincs_invalid_record"
                        " | reason=%s | page=%d",
                        reason, page,
                    )

                    self.stats["invalid"] += 1

                    self.record_invalid(
                        raw_payload={
                            "id": source_id,
                            "endpoint": endpoint,
                            "rejection_reason": reason,
                        },
                        error_type=type(exc).__name__,
                        error_message="Invalid Egyincs record",
                    )

                    continue

                if endpoint == "jobs":

                    deferred_before = self.stats["company_enrichment_deferred"]
                    try:
                        company_name = self.fetch_company_name(
                            record.get(
                                "felan-jobs_select_company"
                            )
                        )
                    except requests.HTTPError:
                        if not opportunities:
                            raise
                        stop_reason = "source_error"
                        break

                    if self.stats["company_enrichment_deferred"] > deferred_before:
                        if not self.optional_company_enrichment:
                            continue
                        opportunity = opportunity.model_copy(update={"raw_payload": {
                            **opportunity.raw_payload,
                            "company_enrichment_status": "authorization_unavailable",
                        }})
                        self.stats["company_enrichment_optional"] += 1

                    if company_name:

                        opportunity = opportunity.model_copy(
                            update={
                                "organization": company_name
                            }
                        )

                opportunities.append(opportunity)

                self.stats["accepted"] += 1
                self.stats[endpoint] += 1

                if opportunity.status == "unknown":
                    self.stats["unknown_status"] += 1

            if stop_reason == "source_error":
                break

            if limit_reached(len(opportunities), limit):
                if (total_pages is not None and page >= total_pages
                        and page_fully_processed):
                    stop_reason = "source_exhausted"
                break

            if new_ids == 0:
                stop_reason = "repeated_page"
                break

            if total_pages is not None:

                if page >= total_pages:
                    stop_reason = "source_exhausted"
                    break

            elif len(records) < page_size:
                stop_reason = "source_exhausted"
                break

        self.endpoint_stop_reasons[endpoint] = stop_reason
        return opportunities

    def rejection_policy_satisfied(self, *, received=None, invalid_records=None):
        """Authorize only an isolated ambiguous type rejection after source exhaustion."""
        records = list(getattr(self, "invalid_records", ()) if invalid_records is None else invalid_records)
        received = self.stats.get("fetched", 0) if received is None else received
        rejected = self.stats.get("invalid", 0)
        if (
            getattr(self, "stop_reason", None) != "source_exhausted"
            or not self.endpoint_stop_reasons
            or any(value != "source_exhausted" for value in self.endpoint_stop_reasons.values())
            or type(received) is not int or received <= 0
            or type(rejected) is not int or rejected != len(records)
            or rejected > self.rejection_policy["max_count"]
            or rejected / received > self.rejection_policy["max_rate"]
            or self.stats.get("accepted", 0) != len(getattr(self, "_last_opportunities", ()))
            or received != (self.stats.get("accepted", 0) + rejected
                            + self.stats.get("duplicates", 0)
                            + self.stats.get("unpublished", 0))
            or (self.stats.get("company_enrichment_deferred", 0) != 0
                and not (self.optional_company_enrichment
                         and self.stats.get("company_enrichment_optional", 0)
                             == self.stats.get("company_enrichment_deferred", 0)))
            or (self.stats.get("company_access_failures", 0) != 0
                and not self.optional_company_enrichment)
        ):
            return False
        return all(
            item.error_type == "ValueError"
            and item.error_message == "Invalid Egyincs record"
            and item.source_name == "egyincs"
            and item.raw_payload.get("endpoint") == "jobs"
            and item.raw_payload.get("rejection_reason") in self.rejection_policy["eligible_reasons"]
            for item in records
        )

    def incremental_coverage_verified(self):
        evidence = self.pagination_evidence
        stats = self.stats

        return (
            self.incremental_window is not None
            and isinstance(evidence, PaginationEvidence)
            and evidence.window == self.incremental_window
            and evidence.boundary_verified
            and getattr(self, "stop_reason", None) == "source_exhausted"
            and not getattr(self, "invalid_records", ())
            and stats.get("invalid", 0) == 0
            and stats.get("duplicates", 0) == 0
            and stats.get("unpublished", 0) == 0
            and stats.get("company_access_failures", 0) == 0
            and stats.get("company_enrichment_deferred", 0) == 0
            and stats.get("accepted", 0) == evidence.expected_total
        )

    def scrape(self):

        self.company_cache.clear()
        self.company_access_blocked = False
        self.pagination_evidence = None

        self.stats = {
            "pages": 0,
            "fetched": 0,
            "duplicates": 0,
            "unpublished": 0,
            "invalid": 0,
            "accepted": 0,
            "unknown_status": 0,
            "company_access_failures": 0,
            "company_enrichment_deferred": 0,
            "company_enrichment_optional": 0,
            "jobs": 0,
            "lp_course": 0,
        }

        self.load_robots()

        seen_ids = set()
        opportunities = []
        self._last_opportunities = opportunities
        self.endpoint_stop_reasons = {}

        if self.endpoint == "all":

            course_limit = None if self.max_jobs is None else self.max_jobs // 4
            job_limit = remaining_limit(self.max_jobs, course_limit)

            plan = [
                ("jobs", job_limit),
                ("lp_course", course_limit),
            ]

        else:

            plan = [
                (self.endpoint, self.max_jobs)
            ]

        for endpoint, limit in plan:

            if limit == 0:
                continue

            try:
                opportunities.extend(
                    self.collect_endpoint(
                        endpoint,
                        limit,
                        seen_ids,
                    )
                )
            except requests.HTTPError:
                if not opportunities:
                    raise
                self.endpoint_stop_reasons[endpoint] = "source_error"
                break

        self.logger.info(
            "Egyincs collection statistics: %s",
            self.stats,
        )

        reasons = set(self.endpoint_stop_reasons.values())
        self.stop_reason = ("source_exhausted" if reasons == {"source_exhausted"}
                            else "source_error" if "source_error" in reasons
                              else "repeated_page" if "repeated_page" in reasons
                            else "requested_limit")

        return opportunities
