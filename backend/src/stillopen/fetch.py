"""Download one job board and decide whether the scan succeeded."""

import json
import time
from dataclasses import dataclass

import httpx

from stillopen.boards import InvalidResponse, count_postings

TIMEOUT = httpx.Timeout(30.0, connect=10.0)


@dataclass(frozen=True)
class FetchResult:
    body: bytes | None
    posting_count: int | None
    error: str | None

    @property
    def succeeded(self) -> bool:
        return self.error is None


def fetch_board(
    client: httpx.Client,
    url: str,
    source: str,
    *,
    attempts: int = 3,
    retry_wait: float = 10.0,
) -> FetchResult:
    """Read a board, retrying problems that are likely to be temporary."""
    for attempt in range(1, attempts + 1):
        result, retryable = _fetch_once(client, url, source)
        if result.succeeded or not retryable or attempt == attempts:
            return result
        time.sleep(retry_wait * attempt)
    raise ValueError("attempts must be at least 1")


def _fetch_once(client: httpx.Client, url: str, source: str) -> tuple[FetchResult, bool]:
    try:
        response = client.get(url)
    except httpx.TimeoutException:
        return FetchResult(None, None, "timeout"), True
    except httpx.TransportError as exc:
        return FetchResult(None, None, f"connection error: {type(exc).__name__}"), True

    body = response.content
    if response.status_code != 200:
        # 404 means the board name is wrong; asking again will not help.
        retryable = response.status_code == 429 or response.status_code >= 500
        return FetchResult(body, None, f"HTTP {response.status_code}"), retryable

    try:
        count = count_postings(source, json.loads(body))
    except ValueError:
        return FetchResult(body, None, "response is not valid JSON"), True
    except InvalidResponse as exc:
        return FetchResult(body, None, str(exc)), True
    return FetchResult(body, count, None), False
