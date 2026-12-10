
import hashlib
import hmac
import json
import re

from dataclasses import dataclass

from scrapers.utils.invalid_records import InvalidRecord


SAFE_ERROR_CODES = frozenset({
    "ValueError",
    "TypeError",
    "KeyError",
    "AttributeError",
    "ValidationError",
    "MissingRequiredField",
    "SourceIdentityError",
})


ITIDA_REJECTION_REASONS = {'Invalid ITIDA URL': 'invalid_url', 'Invalid ITIDA page': 'invalid_page', 'Unsupported ITIDA page': 'unsupported_page', 'Event metadata not found': 'missing_event_metadata', 'Unsupported program type': 'unsupported_program_type', 'Program title not found': 'missing_program_title', 'Program content not found': 'missing_program_content', 'Event title not found': 'missing_event_title', 'Event description not found': 'missing_event_description', 'Unsupported event category': 'unsupported_event_category', 'Observation time must be aware': 'invalid_observation_time', 'Main content not found': 'missing_main_content'}


DEVPOST_REJECTION_REASONS = {
    "Invalid listing record": "invalid_listing_record",
    "Invalid displayed location": "invalid_displayed_location",
    "Missing Devpost URL": "missing_url",
    "Invalid Devpost opportunity URL": "invalid_url",
    "Invalid Devpost source ID": "invalid_source_id",
    "Invalid Devpost record": "invalid_record",
    "Observation time must be timezone-aware": "invalid_observation_time",
    "Missing hackathon title": "missing_title",
    "Missing location information": "missing_location",
    "Canonical URL does not match API URL": "canonical_url_mismatch",
    "Missing hackathon description": "missing_description",
}

EGYINCS_REJECTION_REASONS = frozenset({
    "opportunity_type", "title", "source_url", "source_id", "other_validation",
})
EGYINCS_REJECTION_POLICY_ID = "egyincs-isolated-opportunity-type-v1"


def valid_egyincs_rejection_evidence(*, source, scope, strategy, opportunities,
                                      invalid_records, evidence):
    """Validate the narrow CLI-to-Bronze completion proof for one source-data rejection."""
    if (source != "egyincs" or scope != "jobs" or strategy != "full"
            or not isinstance(evidence, dict)
            or evidence.get("policy") != EGYINCS_REJECTION_POLICY_ID
            or evidence.get("stop_reason") != "source_exhausted"):
        return False
    numeric = ("source_fetched", "source_accepted", "source_invalid", "duplicates", "unpublished")
    if any(type(evidence.get(key)) is not int or evidence[key] < 0 for key in numeric):
        return False
    fetched = evidence["source_fetched"]
    if (fetched <= 0 or evidence["source_invalid"] != 1
            or evidence["source_accepted"] != len(opportunities)
            or evidence["source_invalid"] != len(invalid_records)
            or fetched != sum(evidence[key] for key in numeric[1:])
            or 1 / fetched > 0.001):
        return False
    if len(invalid_records) != 1:
        return False
    record = invalid_records[0]
    return (
        record.source_name == "egyincs"
        and record.error_type == "ValueError"
        and record.error_message == "Invalid Egyincs record"
        and record.raw_payload.get("endpoint") == "jobs"
        and record.raw_payload.get("rejection_reason") == "opportunity_type"
    )


@dataclass(frozen=True, slots=True)
class SanitizedRejection:

    failure_stage: str
    error_code: str
    error_message: str
    source_opportunity_id: str | None
    source_url: str | None
    record_payload: dict


def positive_id(value):

    if type(value) is int:

        if 0 < value <= 9223372036854775807:
            return str(value)

        return None

    if isinstance(value, str):

        if re.fullmatch(r"[1-9][0-9]{0,18}", value):
            return value

    return None


def safe_token(value):

    if not isinstance(value, str):
        return None

    if re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
        return value

    return None


def allowed_value(value, allowed):

    if isinstance(value, str) and value in allowed:
        return value

    return None


class RejectionPolicy:

    def __init__(self, fingerprint_key: bytes):

        if not isinstance(fingerprint_key, bytes):
            raise TypeError(
                "Fingerprint key must be bytes"
            )

        if len(fingerprint_key) < 32:
            raise ValueError(
                "Fingerprint key must contain at least 32 bytes"
            )

        self._fingerprint_key = fingerprint_key

    def fingerprint(self, record: InvalidRecord) -> str:

        serialized = json.dumps(
            {
                "source_name": record.source_name,
                "source_url": record.source_url,
                "raw_payload": record.raw_payload,
                "error_type": record.error_type,
            },
            sort_keys=True,
            ensure_ascii=True,
            separators=(",", ":"),
            allow_nan=False,
        )

        return hmac.new(
            self._fingerprint_key,
            (
                "matchpoint:rejection-evidence:v1|"
                + serialized
            ).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def sanitize(
        self,
        record: InvalidRecord,
    ) -> SanitizedRejection:

        if not isinstance(record, InvalidRecord):

            raise TypeError(
                "Expected an InvalidRecord"
            )

        source = record.source_name
        raw = record.raw_payload

        payload = {
            "policy_version": 1,
            "evidence_fingerprint": self.fingerprint(
                record
            ),
        }

        identifier = None

        def keep(key, value):

            if value is not None:
                payload[key] = value

            return value

        if source == "wuzzuf":

            identifier = keep(
                "api_id",
                safe_token(raw.get("api_id")),
            )

        elif source == "forasna":

            identifier = keep(
                "source_id",
                positive_id(raw.get("source_id")),
            )

        elif source == "egyincs":

            identifier = keep(
                "id",
                positive_id(raw.get("id")),
            )

            keep(
                "endpoint",
                allowed_value(
                    raw.get("endpoint"),
                    {"jobs", "lp_course"},
                ),
            )

            keep(
                "rejection_reason",
                allowed_value(
                    raw.get("rejection_reason"),
                    EGYINCS_REJECTION_REASONS,
                ),
            )

        elif source == "itida":

            keep(
                "rejection_reason",
                ITIDA_REJECTION_REASONS.get(
                    record.error_message, "unclassified"
                ),
            )

            page_type = keep(
                "page_type",
                allowed_value(
                    raw.get("page_type"),
                    {"program", "event"},
                ),
            )

            slug = keep(
                "slug",
                safe_token(raw.get("slug")),
            )

            if page_type and slug:

                identifier = (
                    f"{page_type}:{slug.lower()}"
                )

        elif source == "nti":

            initiative = keep(
                "initiative",
                allowed_value(
                    raw.get("initiative"),
                    {
                        "hire_ready",
                        "upskilling",
                        "creativa",
                    },
                ),
            )

            track_id = keep(
                "track_id",
                positive_id(raw.get("track_id")),
            )

            center_id = keep(
                "center_id",
                positive_id(raw.get("center_id")),
            )

            if initiative and track_id:

                if initiative == "creativa":

                    if center_id:

                        identifier = (
                            f"{initiative}:{track_id}"
                            f":center:{center_id}"
                        )

                elif raw.get("center_id") is None:

                    identifier = (
                        f"{initiative}:{track_id}"
                    )

        elif source == "devpost":

            keep(
                "rejection_reason",
                DEVPOST_REJECTION_REASONS.get(
                    record.error_message, "unclassified"
                ),
            )

            identifier = keep(
                "id",
                positive_id(raw.get("id")),
            )

            keep(
                "open_state",
                allowed_value(
                    raw.get("open_state"),
                    {"open", "upcoming", "closed"},
                ),
            )

        elif source == "un_volunteers":

            identifier = keep(
                "assignment_id",
                positive_id(raw.get("assignment_id")),
            )

        else:

            raise ValueError(
                "Unsupported rejection source"
            )

        error_code = (
            record.error_type
            if record.error_type in SAFE_ERROR_CODES
            else "ScraperRecordError"
        )

        if error_code == "MissingRequiredField":

            stage = "extraction"

        elif error_code == "ValidationError":

            stage = "validation"

        elif error_code == "SourceIdentityError":

            stage = "identity"

        else:

            stage = "mapping"

        return SanitizedRejection(
            failure_stage=stage,
            error_code=error_code,
            error_message=(
                "Source record rejected during collection"
            ),
            source_opportunity_id=identifier,
            source_url=None,
            record_payload=payload,
        )
