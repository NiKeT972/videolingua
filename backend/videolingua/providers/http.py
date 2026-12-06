"""Shared HTTP helper with retries for rate limits and transient server errors."""

import time

import httpx

from videolingua.providers import ProviderError

RETRY_STATUS = {429, 500, 502, 503, 504}


def request(
    method: str,
    url: str,
    *,
    service: str,
    attempts: int = 3,
    backoff: float = 1.5,
    timeout: float = 120.0,
    **kwargs,
) -> httpx.Response:
    last: str = ""
    for attempt in range(1, attempts + 1):
        try:
            resp = httpx.request(method, url, timeout=timeout, **kwargs)
        except httpx.HTTPError as exc:
            last = f"{type(exc).__name__}: {exc}"
        else:
            if resp.status_code < 400:
                return resp
            last = f"HTTP {resp.status_code}: {resp.text[:300]}"
            if resp.status_code not in RETRY_STATUS:
                break
        if attempt < attempts:
            time.sleep(backoff * attempt)
    raise ProviderError(f"{service} request failed ({last})")
