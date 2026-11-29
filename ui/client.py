"""Thin HTTP client for the dpdp-audit API. The API key is only ever sent as a header, never shown or logged."""
import os

import httpx

DEFAULT_URL = "http://127.0.0.1:8000"
TERMINAL = ("done", "failed")


class ApiError(Exception):
    pass


class ApiClient:
    def __init__(self, base_url: str, api_key: str, transport: httpx.BaseTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self._http = httpx.Client(base_url=self.base_url, headers={"X-API-Key": api_key}, timeout=15.0,
                                  transport=transport)

    @classmethod
    def from_env(cls) -> "ApiClient":
        return cls(os.getenv("API_URL", DEFAULT_URL), os.getenv("API_KEY", ""))

    def _call(self, method: str, path: str, **kw):
        try:
            r = self._http.request(method, path, **kw)
        except httpx.HTTPError:
            raise ApiError(f"cannot reach the API at {self.base_url}; is it running?") from None
        if r.status_code == 401:
            raise ApiError("the API rejected the key; check API_KEY in .env")
        if r.status_code == 429:
            wait = r.headers.get("Retry-After", "")
            raise ApiError(f"too many requests; wait {wait} seconds and try again" if wait.isdigit()
                           else "too many requests; wait a minute and try again")
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", "")
            except ValueError:
                detail = ""
            raise ApiError(f"API error {r.status_code}: {detail}"[:300] if detail else f"API error {r.status_code}")
        return r.json()

    def health(self) -> bool:
        try:
            return self._http.get("/health").status_code == 200
        except httpx.HTTPError:
            return False

    def create_scan(self, payload: dict) -> dict:
        return self._call("POST", "/scans", json=payload)

    def list_scans(self, limit: int = 50) -> list[dict]:
        return self._call("GET", "/scans", params={"limit": limit})

    def get_scan(self, scan_id: str) -> dict:
        return self._call("GET", f"/scans/{scan_id}")
