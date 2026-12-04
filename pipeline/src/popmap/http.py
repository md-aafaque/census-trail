"""HTTP access: a generic client name, sane timeouts and polite retries."""

import time
from collections.abc import Callable

import httpx

from popmap import __version__

# Deliberately generic: no personal or contact details are sent to any host.
USER_AGENT = f"pop-map-pipeline/{__version__}"
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
MAX_BACKOFF_SECONDS = 60.0

Sleep = Callable[[float], None]


class FetchError(RuntimeError):
    """A request could not be completed, even after retries."""


def make_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": USER_AGENT},
        timeout=httpx.Timeout(120.0, connect=20.0),
        follow_redirects=True,
        transport=transport,
    )


def get_with_retries(
    client: httpx.Client,
    url: str,
    *,
    attempts: int = 5,
    base_delay: float = 3.0,
    sleep: Sleep = time.sleep,
) -> httpx.Response:
    """GET `url`, retrying transport errors and 429/5xx with exponential backoff.

    Returns the last response (whatever its status) once retries are used up.
    Raises FetchError if no response was ever received.
    """
    for attempt in range(1, attempts + 1):
        try:
            response = client.get(url)
        except httpx.TransportError as exc:
            if attempt == attempts:
                raise FetchError(f"{type(exc).__name__}: {exc}") from exc
        else:
            if response.status_code not in RETRY_STATUSES or attempt == attempts:
                return response
        sleep(min(base_delay * 2 ** (attempt - 1), MAX_BACKOFF_SECONDS))
    raise AssertionError("unreachable")  # pragma: no cover


def probe(client: httpx.Client, url: str, *, timeout: float = 15.0) -> tuple[bool, str]:
    """Check whether a host answers at all, without downloading the body."""
    try:
        with client.stream("GET", url, timeout=httpx.Timeout(timeout)) as response:
            return True, f"HTTP {response.status_code}"
    except httpx.TransportError as exc:
        return False, f"{type(exc).__name__}: {exc}"
