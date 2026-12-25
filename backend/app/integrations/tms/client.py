
import asyncio
import time
from collections import deque
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from app.core.config import settings


class TMSClient:
    """Reusable async client for the Dellivery TMS API."""

    MAX_RETRIES = 3
    REQUESTS_PER_MINUTE = 30

    def __init__(self, api_key: str | None = None):
        resolved_api_key = (
            settings.TMS_API_KEY if api_key is None else api_key
        )

        if not isinstance(resolved_api_key, str) or not resolved_api_key.strip():
            raise ValueError("TMS API key cannot be empty.")

        self.base_url = settings.TMS_BASE_URL.rstrip("/")
        self.headers = {
            "Authorization": f"Bearer {resolved_api_key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=self.headers,
            timeout=settings.TMS_TIMEOUT_SECONDS,
        )

        # Track request timestamps to respect the TMS rate limit.
        self.request_times = deque()
        self.rate_limit_lock = asyncio.Lock()

    async def _wait_for_rate_limit(self):
        async with self.rate_limit_lock:
            while True:
                now = time.monotonic()

                # Remove requests older than 60 seconds.
                while (
                    self.request_times
                    and now - self.request_times[0] >= 60
                ):
                    self.request_times.popleft()

                if len(self.request_times) < self.REQUESTS_PER_MINUTE:
                    self.request_times.append(now)
                    return

                wait_time = 60 - (
                    now - self.request_times[0]
                )
                await asyncio.sleep(wait_time)

    @staticmethod
    def _retry_after(response: httpx.Response) -> float:
        value = response.headers.get("Retry-After")

        if not value:
            return 2.0

        try:
            return max(0.0, float(value))
        except ValueError:
            try:
                retry_time = parsedate_to_datetime(value)

                if retry_time.tzinfo is None:
                    retry_time = retry_time.replace(
                        tzinfo=timezone.utc
                    )

                return max(
                    0.0,
                    (
                        retry_time - datetime.now(timezone.utc)
                    ).total_seconds(),
                )
            except (TypeError, ValueError):
                return 2.0

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict | None = None,
        json: dict | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        headers = {}

        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        for attempt in range(self.MAX_RETRIES + 1):
            await self._wait_for_rate_limit()

            try:
                response = await self.client.request(
                    method=method,
                    url=path,
                    params=params,
                    json=json,
                    headers=headers,
                )

                # TMS rate limit.
                if response.status_code == 429:
                    if attempt == self.MAX_RETRIES:
                        response.raise_for_status()

                    await asyncio.sleep(
                        self._retry_after(response)
                    )
                    continue

                # Retry temporary server errors.
                if response.status_code >= 500:
                    if attempt == self.MAX_RETRIES:
                        response.raise_for_status()

                    await asyncio.sleep(2 ** attempt)
                    continue

                response.raise_for_status()

                if response.status_code == 204 or not response.content:
                    return None

                return response.json()

            except (
                httpx.TimeoutException,
                httpx.TransportError,
            ):
                if attempt == self.MAX_RETRIES:
                    raise

                await asyncio.sleep(2 ** attempt)

        raise RuntimeError(
            "TMS request failed after all retries"
        )

    async def close(self):
        await self.client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):
        await self.close()
