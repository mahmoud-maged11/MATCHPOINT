"""Allowlisted, non-persistent source coverage summaries for the Collector CLI."""

from scrapers.collection_result import StopReason


_COUNTER_KEYS = frozenset({
    "accepted",
    "active_accepted",
    "closed",
    "company_access_failures",
    "company_enrichment_deferred",
    "company_request_failures",
    "confidential_companies",
    "courses_attempted",
    "courses_discovered",
    "courses_duplicate",
    "details_fetched",
    "details_missing",
    "discovered",
    "discovery_pages",
    "duplicates",
    "event_pages",
    "events_discovered",
    "expired",
    "fetched",
    "identity_conflicts",
    "inactive",
    "invalid",
    "invalid_course_links",
    "invalid_discovery_links",
    "invalid_links",
    "last_reported_total",
    "listing_pages",
    "non_egyptian",
    "online_accepted",
    "onsite_accepted",
    "open_accepted",
    "pagination_anomalies",
    "pagination_overlaps",
    "pages",
    "processed",
    "programs_discovered",
    "repeated_pages",
    "robots_status",
    "total_changes",
    "unavailable",
    "unknown",
    "unknown_accepted",
    "unknown_status",
    "unprocessed",
    "upcoming_accepted",
})

_SCOPE_GROUPS = {
    "egyincs": (
        "endpoint_results",
        ("jobs", "lp_course"),
        ("completed", "stop_reason", "accepted", "pages"),
    ),
    "itida": (
        "scope_results",
        ("programs", "events"),
        ("completed", "stop_reason", "accepted"),
    ),
    "nti": (
        "initiative_results",
        ("hire_ready", "upskilling", "creativa"),
        (
            "discovered",
            "processed",
            "listing_pages_fetched",
            "courses_discovered",
            "courses_attempted",
            "courses_duplicate",
            "accepted",
            "issues",
            "stop_reason",
        ),
    ),
    "devpost": (
        "status_results",
        ("open", "upcoming"),
        (
            "pages",
            "processed",
            "accepted",
            "unprocessed",
            "stop_reason",
            "completed",
        ),
    ),
}

_SAFE_STOP_REASONS = frozenset(reason.value for reason in StopReason) | {
    "not_started",
    "discovered",
}


def _coverage_status(stop_reason):
    if stop_reason in {"source_exhausted", "input_exhausted"}:
        return "exhausted_in_declared_scope"
    if stop_reason == "requested_limit":
        return "bounded"
    if stop_reason == "not_started":
        return "not_started"
    if stop_reason in _SAFE_STOP_REASONS:
        return "incomplete"
    return "unverified"


def _safe_value(key, value):
    if key == "completed":
        return value if type(value) is bool else None

    if key == "stop_reason":
        return value if isinstance(value, str) and value in _SAFE_STOP_REASONS else None

    if key == "issues":
        if not isinstance(value, (list, tuple)):
            return None
        return [
            item for item in value
            if isinstance(item, str) and item in _SAFE_STOP_REASONS
        ]

    if type(value) is int and value >= 0:
        return value

    return None


def build_coverage_report(source, stats, *, limits=None, stop_reason=None):
    """Return only approved counters and source-specific coverage scopes.

    Raw URLs, records, labels, exception messages, and arbitrary stats keys are
    deliberately excluded.
    """
    stats = stats if isinstance(stats, dict) else {}
    counters = {
        key: stats[key]
        for key in sorted(_COUNTER_KEYS)
        if key in stats and type(stats[key]) is int and stats[key] >= 0
    }
    if "stop_reason" in stats:
        stop_reason = _safe_value("stop_reason", stats["stop_reason"])
        if stop_reason is not None:
            counters["stop_reason"] = stop_reason

    scopes = {}
    group = _SCOPE_GROUPS.get(source)
    if group is not None:
        group_key, scope_names, field_names = group
        source_scopes = stats.get(group_key)
        if isinstance(source_scopes, dict):
            for scope_name in scope_names:
                report = source_scopes.get(scope_name)
                if not isinstance(report, dict):
                    continue
                safe_report = {}
                for field in field_names:
                    if field not in report:
                        continue
                    value = _safe_value(field, report[field])
                    if value is not None:
                        safe_report[field] = value
                scopes[scope_name] = safe_report

    if stop_reason is None:
        stop_reason = stats.get("stop_reason")
    safe_stop_reason = _safe_value("stop_reason", stop_reason)
    result = {
        "counters": counters,
        "scopes": scopes,
        "coverage_status": _coverage_status(safe_stop_reason),
    }
    for scope in scopes.values():
        scope["coverage_status"] = _coverage_status(
            scope.get("stop_reason")
        )
    if isinstance(limits, dict):
        safe_limits = {}
        for key in ("max_jobs", "max_pages", "page_size"):
            value = limits.get(key)
            if type(value) is int and value > 0:
                safe_limits[key] = value
        endpoint = limits.get("endpoint")
        if endpoint in {"all", "jobs", "lp_course"}:
            safe_limits["endpoint"] = endpoint
        mode = limits.get("mode")
        if mode in {"api", "html", "live"}:
            safe_limits["mode"] = mode
        result["limits"] = safe_limits
    return result
