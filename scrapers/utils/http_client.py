import requests

from requests.adapters import HTTPAdapter
from urllib.parse import urlsplit
from urllib3.util.retry import Retry

from scrapers.config import (
    REQUEST_TIMEOUT,
    MAX_RETRIES,
    REQUEST_DELAY
)

from scrapers.source_config import SourceConfig
from scrapers.utils.logger import get_logger
from scrapers.utils.rate_limiter import RateLimiter


def sanitize_url_for_log(url: str) -> str:
    """Return allowlisted URL metadata without user-controlled URL values."""
    try:
        parsed = urlsplit(url)
    except (TypeError, ValueError):
        return "http-url-invalid"

    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"} or not parsed.hostname:
        return "http-url-invalid"
    return f"http-url scheme={scheme} host=redacted path=redacted"


def _sanitize_log_value(value):
    if isinstance(value, BaseException):
        return type(value).__name__
    if isinstance(value, str) and value.lower().startswith(("http://", "https://")):
        return sanitize_url_for_log(value)
    return value


class _HttpLogSanitizer:
    def filter(self, record):
        if isinstance(record.args, tuple):
            record.args = tuple(_sanitize_log_value(value) for value in record.args)
        elif isinstance(record.args, dict):
            record.args = {
                key: _sanitize_log_value(value)
                for key, value in record.args.items()
            }
        return True


class HTTPClient:

    def __init__(self, source_config: SourceConfig | None = None):

        self.source_config = source_config

        self.request_timeout = (
            source_config.request_timeout
            if source_config is not None
            else REQUEST_TIMEOUT
        )

        self.max_retries = (
            source_config.max_retries
            if source_config is not None
            else MAX_RETRIES
        )

        self.request_delay = (
            source_config.request_delay
            if source_config is not None
            else REQUEST_DELAY
        )

        self.rate_limiter = RateLimiter(self.request_delay)

        self.logger = get_logger("http_client")
        self.logger.addFilter(_HttpLogSanitizer())

        self.session = requests.Session()

        self.session.headers.update({
            "User-Agent": "MATCHPOINT/1.0"
        })

        retry_strategy = Retry(
            total=self.max_retries,
            connect=0,
            read=0,
            other=0,
            backoff_factor=2,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
            respect_retry_after_header=True
        )

        adapter = HTTPAdapter(
            max_retries=retry_strategy
        )

        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

    def get(
        self,
        url: str,
        params: dict | None = None,
        *,
        allow_redirects: bool = True,
    ):

        if (
            self.source_config is not None
            and not self.source_config.enabled
        ):
            raise PermissionError(
                "Live collection is disabled for this source"
            )

        self.logger.info(f"Requesting: {url}")

        try:

            self.rate_limiter.wait()

            response = self.session.get(
                url,
                params=params,
                timeout=self.request_timeout,
                allow_redirects=allow_redirects
            )

            response.raise_for_status()

            self.logger.info(
                f"Request successful: {response.status_code}"
            )

            return response

        except requests.RequestException as error:

            self.logger.error(
                f"Request failed: {error}"
            )

            raise

    def post(
            self,
            url: str,
            data: dict | None = None,
            headers: dict | None = None
    ):

        if (
                self.source_config is not None
                and not self.source_config.enabled
        ):
            raise PermissionError(
                "Live collection is disabled for this source"
            )

        self.logger.info(f"POST Requesting: {url}")

        try:
            self.rate_limiter.wait()

            response = self.session.post(
                url,
                data=data,
                headers=headers,
                timeout=self.request_timeout,
                allow_redirects=False
            )

            response.raise_for_status()

            if 300 <= response.status_code < 400:
                raise requests.HTTPError(
                    "Unexpected POST redirect",
                    response=response
                )

            self.logger.info(
                f"POST successful: {response.status_code}"
            )

            return response

        except requests.RequestException as error:

            self.logger.error(
                f"POST request failed: {error}"
            )

            raise

    def close(self):

        self.session.close()
