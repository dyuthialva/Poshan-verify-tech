"""Integration boundary between external/simulated Poshan Tracker and Poshan Verify.

Keeping this client behind an abstract interface lets an authorised government
API replace the local simulated tracker without modifying business logic.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from abc import ABC, abstractmethod

from flask import current_app

from app.utils.errors import AppError


class BasePoshanTrackerClient(ABC):
    """Abstract interface for fetching records from a Poshan Tracker API."""

    source_name: str = "POSHAN_TRACKER_API"

    @abstractmethod
    def fetch_centres(self) -> list[dict]:
        """Fetch Anganwadi centre records."""

    @abstractmethod
    def fetch_children(self) -> list[dict]:
        """Fetch child records."""

    @abstractmethod
    def fetch_measurements(self) -> list[dict]:
        """Fetch measurement records."""

    @abstractmethod
    def fetch_referrals(self) -> list[dict]:
        """Fetch referral records."""


class LocalMockTrackerClient(BasePoshanTrackerClient):
    """Fetches synthetic data via the local Flask /mock-tracker/* HTTP contract."""

    source_name = "SIMULATED_POSHAN_TRACKER"

    def _get_records(self, path: str) -> list[dict]:
        client = current_app.test_client()
        response = client.get(path)
        payload = response.get_json(silent=True) or {}
        if response.status_code >= 400:
            message = payload.get("error", {}).get("message") or f"Mock tracker request failed ({response.status_code})"
            raise AppError(message, status_code=502, code="tracker_upstream_error")
        records = payload.get("records")
        if not isinstance(records, list):
            raise AppError(f"Invalid payload shape from {path}.", status_code=502, code="tracker_invalid_payload")
        return records

    def fetch_centres(self) -> list[dict]:
        return self._get_records("/mock-tracker/centres")

    def fetch_children(self) -> list[dict]:
        return self._get_records("/mock-tracker/children")

    def fetch_measurements(self) -> list[dict]:
        return self._get_records("/mock-tracker/measurements")

    def fetch_referrals(self) -> list[dict]:
        return self._get_records("/mock-tracker/referrals")


class HttpPoshanTrackerClient(BasePoshanTrackerClient):
    """HTTP client adapter for an external/authorised Poshan Tracker API base URL."""

    def __init__(self, base_url: str, timeout_seconds: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.source_name = f"HTTP_TRACKER:{self.base_url}"

    def _get_records(self, endpoint: str) -> list[dict]:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise AppError(
                f"Failed to fetch tracker data from {url}: {exc}",
                status_code=502,
                code="tracker_upstream_error",
            ) from exc

        records = payload.get("records") if isinstance(payload, dict) else payload
        if not isinstance(records, list):
            raise AppError(f"Invalid response payload from {url}.", status_code=502, code="tracker_invalid_payload")
        return records

    def fetch_centres(self) -> list[dict]:
        return self._get_records("/centres")

    def fetch_children(self) -> list[dict]:
        return self._get_records("/children")

    def fetch_measurements(self) -> list[dict]:
        return self._get_records("/measurements")

    def fetch_referrals(self) -> list[dict]:
        return self._get_records("/referrals")


def get_tracker_client() -> BasePoshanTrackerClient:
    """Resolve the active tracker client based on application configuration."""
    base_url = (current_app.config.get("TRACKER_API_BASE_URL") or "").strip()
    if base_url:
        return HttpPoshanTrackerClient(base_url=base_url)
    return LocalMockTrackerClient()
