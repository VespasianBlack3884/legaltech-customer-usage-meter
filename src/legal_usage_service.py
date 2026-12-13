"""Meter customer work in a small legal-tech service."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"Infrai request failed: {code}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiAccountClient:
    """A deliberately small REST client for the account control plane."""

    def __init__(self, api_key: str | None = None, opener: Any = urllib.request.urlopen) -> None:
        self.api_key = api_key or os.environ.get("INFRAI_API_KEY")
        if not self.api_key:
            raise ValueError("INFRAI_API_KEY is required")
        self.opener = opener

    def _request(self, method: str, path: str, query: dict[str, str] | None = None,
                 body: dict[str, Any] | None = None) -> dict[str, Any]:
        url = "https://api.infrai.cc/v1" + path.removeprefix("/v1")
        if query:
            url += "?" + urllib.parse.urlencode(query)
        payload = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json"}
        if payload is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=payload, headers=headers, method=method)
        for attempt in range(3):
            try:
                with self.opener(request) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode("utf-8"))
                    if not envelope.get("ok"):
                        error = envelope.get("error") or {}
                        raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
                    return envelope
            except urllib.error.HTTPError as exc:
                try:
                    envelope = json.loads(exc.read().decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    envelope = {}
                if envelope:
                    error = envelope.get("error") or {}
                    if not envelope.get("ok"):
                        raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, exc.code)
                if exc.code != 429 or attempt == 2:
                    raise
                retry_after = exc.headers.get("Retry-After")
                time.sleep(float(retry_after) if retry_after else 2**attempt)
        raise RuntimeError("request retry loop ended unexpectedly")

    def usage_timeseries(self) -> dict[str, Any]:
        return self._request("GET", "/v1/account/usage/timeseries")

    def usage(self) -> dict[str, Any]:
        return self._request("GET", "/v1/account/usage")

    def create_temporary_key(self, name: str) -> dict[str, Any]:
        return self._request("POST", "/v1/account/keys/create", body={
            "name": name,
            "scopes": ["account.usage"],
            "idempotency_key": f"{name}-create",
        })

    def rotate_temporary_key(self, key_id: str) -> dict[str, Any]:
        return self._request("POST", f"/v1/account/keys/rotate/{key_id}", body={
            "grace_hours": 1,
            "idempotency_key": f"{key_id}-rotate",
        })

    def revoke_temporary_key(self, key_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/v1/account/keys/revoke/{key_id}")


@dataclass(frozen=True)
class MatterEvent:
    customer_id: str
    matter_id: str
    kind: str


EVENT_UNITS = {
    "matter_intake": 1,
    "signed_document_delivery": 1,
    "deadline_follow_up": 1,
}


def meter_events(events: list[MatterEvent]) -> dict[str, dict[str, int]]:
    """Return customer totals, rejecting events outside the billing decision."""
    totals: dict[str, dict[str, int]] = {}
    for event in events:
        if event.kind not in EVENT_UNITS:
            raise ValueError(f"unsupported matter event: {event.kind}")
        customer = totals.setdefault(event.customer_id, {})
        customer[event.kind] = customer.get(event.kind, 0) + EVENT_UNITS[event.kind]
    return totals


def build_billing_snapshot(events: list[MatterEvent], account: InfraiAccountClient) -> dict[str, Any]:
    local = meter_events(events)
    remote = account.usage_timeseries()
    current = account.usage()
    return {"customers": local, "account_usage_timeseries": remote.get("data"), "account_usage": current.get("data")}


def main() -> None:
    events = [
        MatterEvent("acme-law", "matter-104", "matter_intake"),
        MatterEvent("acme-law", "matter-104", "signed_document_delivery"),
        MatterEvent("acme-law", "matter-104", "deadline_follow_up"),
    ]
    snapshot = build_billing_snapshot(events, InfraiAccountClient())
    print(json.dumps(snapshot, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
